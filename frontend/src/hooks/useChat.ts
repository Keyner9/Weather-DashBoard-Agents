import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api/client";
import type { ChatMessage } from "../api/types";

const STORAGE_KEY = "chat:conversation";

function readStoredId(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeId(id: string | null) {
  try {
    if (id) window.localStorage.setItem(STORAGE_KEY, id);
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Sin persistencia local: el historial sigue en el servidor, solo se pierde el enlace al recargar.
  }
}

export interface ChatState {
  /** Hay una conversación guardada a la que se puede volver. */
  hasConversation: boolean;
  messages: ChatMessage[];
  /** Hay una pregunta esperando respuesta. */
  pending: boolean;
  /** Se está recuperando el historial guardado. */
  loading: boolean;
  /** Error de la API (red, validación, límite de uso), distinto de un run fallido del agente. */
  error: string | null;
  send: (text: string) => Promise<void>;
  reset: () => void;
}

/** Conversación con el agente. El id se guarda en el navegador y el historial en el servidor. */
export function useChat(enabled: boolean): ChatState {
  const [conversationId, setConversationId] = useState<string | null>(readStoredId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loadedFor = useRef<string | null>(null);

  // Recupera el historial la primera vez que se abre el panel.
  useEffect(() => {
    if (!enabled || !conversationId || loadedFor.current === conversationId) return;
    loadedFor.current = conversationId;
    const controller = new AbortController();
    setLoading(true);
    api
      .conversation(conversationId, controller.signal)
      .then((data) => setMessages(data.messages))
      .catch((failure: unknown) => {
        if (controller.signal.aborted) return;
        if (failure instanceof ApiError && failure.code === "conversation_not_found") {
          storeId(null);
          setConversationId(null);
        } else {
          setError("No se pudo recuperar el historial.");
        }
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [enabled, conversationId]);

  const send = useCallback(
    async (text: string) => {
      const optimistic: ChatMessage = { id: -Date.now(), role: "user", content: text, created_at: new Date().toISOString() };
      setMessages((current) => [...current, optimistic]);
      setError(null);
      setPending(true);
      try {
        const data = await api.chat(text, conversationId);
        if (data.conversation_id !== conversationId) {
          loadedFor.current = data.conversation_id; // ya tenemos sus mensajes: no hay que recargarlos
          storeId(data.conversation_id);
          setConversationId(data.conversation_id);
        }
        setMessages((current) => [...current.filter((message) => message.id !== optimistic.id), ...data.messages]);
      } catch (failure) {
        setMessages((current) => current.filter((message) => message.id !== optimistic.id));
        setError(failure instanceof ApiError ? failure.message : "No hay conexión con el servidor.");
      } finally {
        setPending(false);
      }
    },
    [conversationId],
  );

  const reset = useCallback(() => {
    storeId(null);
    loadedFor.current = null;
    setConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  return { hasConversation: conversationId !== null, messages, pending, loading, error, send, reset };
}
