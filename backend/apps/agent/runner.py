"""Ciclo del agente: modelo -> herramientas -> modelo, con registro de cada paso."""
import json
import logging
import time
from datetime import datetime, timezone

from django.conf import settings
from django.db import transaction

from . import llm, tools
from .grounding import looks_garbled, ungrounded_figures
from .models import Conversation, Message, Run, ToolCall
from .prompts import build_system_prompt

logger = logging.getLogger(__name__)

GARBLED_MESSAGE = "El modelo devolvió una respuesta ilegible. Intenta de nuevo."
STEP_LIMIT_MESSAGE = "No pude completar la consulta en el número de pasos permitido. Reformula la pregunta con más detalle."


def _history(conversation: Conversation, exclude_id: int) -> list[dict]:
    """Mensajes previos como contexto (solo texto, sin las llamadas a herramientas)."""
    previous = conversation.messages.exclude(id=exclude_id).order_by("-id")[: settings.AGENT_HISTORY_MESSAGES]
    return [{"role": message.role, "content": message.content} for message in reversed(list(previous))]


def _assistant_turn(message) -> dict:
    """Mensaje del modelo con sus tool_calls, en el formato que espera la API."""
    return {
        "role": "assistant",
        "content": message.content or "",
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.function.name, "arguments": call.function.arguments or "{}"},
            }
            for call in message.tool_calls
        ],
    }


def _finish(run: Run, text: str, status: str, error_code: str = "", ungrounded: list | None = None) -> Run:
    with transaction.atomic():
        answer = Message.objects.create(conversation=run.conversation, role=Message.Role.ASSISTANT, content=text)
        run.answer = answer
        run.status = status
        run.error_code = error_code
        run.ungrounded_figures = ungrounded or []
        run.finished_at = datetime.now(timezone.utc)
        run.save()
    return run


def run_agent(conversation: Conversation, text: str) -> Run:
    """Responde un mensaje del usuario y deja todo guardado. No lanza: un fallo queda en el run."""
    question = Message.objects.create(conversation=conversation, role=Message.Role.USER, content=text)
    run = Run.objects.create(conversation=conversation, question=question, model=settings.LLM_MODEL)

    now = datetime.now(timezone.utc)
    messages = [
        {"role": "system", "content": build_system_prompt(now)},
        *_history(conversation, exclude_id=question.id),
        {"role": "user", "content": text},
    ]
    outputs: list[dict] = []
    position = 0
    retried_garbled = False

    try:
        for _ in range(settings.LLM_MAX_STEPS):
            reply = llm.completion(messages, tools.TOOL_SPECS).choices[0].message
            if not getattr(reply, "tool_calls", None):
                answer = (reply.content or "").strip() or "No obtuve una respuesta del modelo. Intenta de nuevo."
                if looks_garbled(answer):
                    # Falla conocida de los modelos de razonamiento: se pide la respuesta una vez más.
                    logger.warning("agente: run=%s respuesta ilegible del modelo", run.id)
                    if not retried_garbled:
                        retried_garbled = True
                        continue
                    return _finish(run, GARBLED_MESSAGE, Run.Status.FAILED, "llm_bad_response")
                bad = ungrounded_figures(answer, outputs)
                if bad:
                    logger.warning("agente: run=%s cifras sin respaldo en herramientas: %s", run.id, bad)
                return _finish(run, answer, Run.Status.COMPLETED, ungrounded=bad)

            messages.append(_assistant_turn(reply))
            for call in reply.tool_calls:
                started = time.monotonic()
                ok, output, arguments = tools.run_tool(call.function.name, call.function.arguments, now)
                ToolCall.objects.create(
                    run=run,
                    position=position,
                    name=call.function.name,
                    arguments=arguments,
                    ok=ok,
                    output=output,
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                position += 1
                if ok:
                    outputs.append(output)
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(output, ensure_ascii=False)})
        return _finish(run, STEP_LIMIT_MESSAGE, Run.Status.FAILED, "max_steps")
    except llm.LLMError as exc:
        return _finish(run, exc.message, Run.Status.FAILED, exc.code)
    except Exception:
        logger.exception("agente: falla inesperada en el run %s", run.id)
        return _finish(run, "Ocurrió un error inesperado. Intenta de nuevo.", Run.Status.FAILED, "internal_error")
