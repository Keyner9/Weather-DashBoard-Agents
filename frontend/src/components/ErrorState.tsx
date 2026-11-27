import { Alert, Button } from "antd";
import { ApiError } from "../api/client";

interface Props {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof TypeError) return "No hay conexión con el servidor.";
  return "Ocurrió un error inesperado.";
}

export function ErrorState({ error, onRetry, title = "No se pudieron cargar los datos" }: Props) {
  return (
    <Alert
      type="error"
      showIcon
      message={title}
      description={errorMessage(error)}
      action={
        onRetry && (
          <Button size="small" onClick={onRetry}>
            Reintentar
          </Button>
        )
      }
    />
  );
}
