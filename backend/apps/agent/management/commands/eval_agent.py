import time
from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

from apps.agent import evaluation, runner
from apps.agent.models import Conversation


class Command(BaseCommand):
    help = "Corre el set de evaluación del agente contra el modelo configurado (LLM_MODEL) y calcula el puntaje."

    def add_arguments(self, parser):
        parser.add_argument("--cases", help="Ruta a otro cases.json.")
        parser.add_argument("--pause", type=float, default=8.0, help="Segundos entre preguntas (límites del plan gratis).")
        parser.add_argument("--min-score", type=float, default=0.8, help="Por debajo de este puntaje el comando termina con error.")
        parser.add_argument("--keep", action="store_true", help="No borrar las conversaciones creadas.")

    def handle(self, *args, **options):
        from pathlib import Path

        cases = evaluation.load_cases(Path(options["cases"]) if options["cases"] else None)
        results = []
        for index, case in enumerate(cases):
            if index:
                time.sleep(options["pause"])
            conversation = Conversation.objects.create()
            run = runner.run_agent(conversation, case["pregunta"])
            result = evaluation.score_case(case, run, datetime.now(timezone.utc))
            results.append(result)

            mark = self.style.SUCCESS("OK  ") if result.passed else self.style.ERROR("FALLA")
            self.stdout.write(f"{mark} {case['id']}")
            if not result.passed:
                failed = ", ".join(name for name, ok in result.checks.items() if not ok)
                self.stdout.write(f"     falló: {failed} {result.detail}")
                self.stdout.write(f"     respuesta: {(run.answer.content if run.answer else '')[:200]!r} (estado={run.status} {run.error_code})")
            if not options["keep"]:
                conversation.delete()

        summary = evaluation.summarize(results)
        self.stdout.write(f"\nModelo: {run.model}")
        self.stdout.write(f"Puntaje: {summary['aprobados']}/{summary['casos']} = {summary['puntaje']:.0%}")
        if summary["puntaje"] < options["min_score"]:
            raise CommandError(f"Puntaje por debajo del mínimo ({options['min_score']:.0%}).")
