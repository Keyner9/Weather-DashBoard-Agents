import uuid

from django.db import models


class Conversation(models.Model):
    """Hilo de chat. El id (UUID) lo guarda el navegador para recuperar el historial."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return str(self.id)


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "Usuario"
        ASSISTANT = "assistant", "Asistente"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Run(models.Model):
    """Una ejecución del agente: responde un mensaje del usuario."""

    class Status(models.TextChoices):
        RUNNING = "running", "En curso"
        COMPLETED = "completed", "Completada"
        FAILED = "failed", "Fallida"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="runs")
    question = models.OneToOneField(Message, on_delete=models.CASCADE, related_name="run")
    answer = models.OneToOneField(Message, null=True, blank=True, on_delete=models.SET_NULL, related_name="answered_by")
    model = models.CharField(max_length=100)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    # Código corto del fallo (llm_timeout, llm_auth...). Nunca el texto del error del proveedor.
    error_code = models.CharField(max_length=40, blank=True)
    # Cifras con unidad en la respuesta que no aparecen en la salida de las herramientas.
    ungrounded_figures = models.JSONField(default=list, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)


class ToolCall(models.Model):
    """Llamada a una herramienta dentro de un run: argumentos y salida saneada."""

    run = models.ForeignKey(Run, on_delete=models.CASCADE, related_name="tool_calls")
    position = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=50)
    arguments = models.JSONField(default=dict)
    ok = models.BooleanField()
    output = models.JSONField(default=dict)
    duration_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["run_id", "position"]
