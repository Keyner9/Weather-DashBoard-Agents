import uuid

from django.db.models import Prefetch
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.weather.api.errors import InvalidParam

from . import runner
from .models import Conversation, Message, Run, ToolCall

MAX_MESSAGE_CHARS = 500


class AgentRateThrottle(AnonRateThrottle):
    """Cada pregunta cuesta una llamada al modelo: límite más estricto."""

    scope = "agent"


def serialize_tool_call(call: ToolCall) -> dict:
    return {
        "name": call.name,
        "arguments": call.arguments,
        "ok": call.ok,
        "output": call.output,
        "duration_ms": call.duration_ms,
    }


def serialize_message(message: Message, run: Run | None = None) -> dict:
    data = {"id": message.id, "role": message.role, "content": message.content, "created_at": message.created_at}
    if run is not None:
        data["run"] = {
            "status": run.status,
            "error_code": run.error_code,
            "model": run.model,
            "ungrounded_figures": run.ungrounded_figures,
            "tool_calls": [serialize_tool_call(call) for call in run.tool_calls.all()],
        }
    return data


def _parse_conversation_id(value) -> uuid.UUID | None:
    if value in (None, ""):
        return None
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise InvalidParam("'conversation_id' no es válido.", "invalid_conversation_id")


@api_view(["POST"])
@throttle_classes([AgentRateThrottle])
def chat(request):
    """Responde una pregunta. Sin conversation_id abre una conversación nueva."""
    body = request.data if isinstance(request.data, dict) else {}
    text = body.get("message")
    if not isinstance(text, str) or not text.strip():
        raise InvalidParam("Escribe una pregunta.", "empty_message")
    text = text.strip()
    if len(text) > MAX_MESSAGE_CHARS:
        raise InvalidParam(f"La pregunta supera los {MAX_MESSAGE_CHARS} caracteres.", "message_too_long")

    conversation_id = _parse_conversation_id(body.get("conversation_id"))
    if conversation_id is None:
        conversation = Conversation.objects.create()
    else:
        conversation = Conversation.objects.filter(id=conversation_id).first()
        if conversation is None:
            raise InvalidParam("La conversación no existe.", "conversation_not_found")

    run = runner.run_agent(conversation, text)
    return Response(
        {
            "conversation_id": conversation.id,
            "messages": [serialize_message(run.question), serialize_message(run.answer, run)],
        }
    )


@api_view(["GET"])
def conversation_detail(request, conversation_id: uuid.UUID):
    """Historial completo de una conversación, con las herramientas usadas en cada respuesta."""
    conversation = Conversation.objects.filter(id=conversation_id).first()
    if conversation is None:
        raise InvalidParam("La conversación no existe.", "conversation_not_found")
    runs = Run.objects.filter(conversation=conversation).prefetch_related(Prefetch("tool_calls"))
    by_answer = {run.answer_id: run for run in runs if run.answer_id}
    messages = conversation.messages.all()
    return Response(
        {
            "conversation_id": conversation.id,
            "messages": [serialize_message(message, by_answer.get(message.id)) for message in messages],
        }
    )
