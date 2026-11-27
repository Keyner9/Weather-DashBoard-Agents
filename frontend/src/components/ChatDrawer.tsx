import { ExclamationCircleOutlined, InfoCircleOutlined, PlusOutlined, SendOutlined } from "@ant-design/icons";
import { Alert, Button, Drawer, Empty, Input, Popover, Skeleton, Space, Tag } from "antd";
import { useEffect, useRef, useState } from "react";
import type { ChatMessage, ToolCallInfo } from "../api/types";
import type { ChatState } from "../hooks/useChat";
import { describeArguments, describeEvidence, TOOL_LABEL } from "../lib/chat";
import { formatDecimal } from "../lib/format";

const MAX_CHARS = 500;
const EXAMPLES = [
  "¿Cuál es la temperatura promedio de Bogotá en todo el histórico?",
  "Compara la humedad máxima de Barranquilla y Cali.",
  "¿Cuál es la lectura más reciente en Medellín?",
];

function RunDetails({ calls }: { calls: ToolCallInfo[] }) {
  if (calls.length === 0) {
    return <div className="chat-info-empty">No se consultaron datos para esta respuesta.</div>;
  }
  return (
    <div className="chat-info">
      <div className="chat-info-title">Herramientas usadas ({calls.length})</div>
      <ul className="chat-tools">
        {calls.map((call, index) => (
          <li key={index}>
            <div className="chat-tool-head">
              <strong>{TOOL_LABEL[call.name] ?? call.name}</strong>
              {call.ok ? <Tag color="success">ok</Tag> : <Tag color="error">error</Tag>}
            </div>
            <div className="chat-tool-args">
              {describeArguments(call).map(([label, value]) => (
                <span key={label}>
                  {label}: <code>{value}</code>
                </span>
              ))}
            </div>
            <div className="chat-tool-evidence">{describeEvidence(call)}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Bubble({ message }: { message: ChatMessage }) {
  const run = message.run;
  const failed = run?.status === "failed";
  // El detalle va en un globo de información: se ve al pasar el mouse o al tocar el ícono.
  const hasInfo = Boolean(run) && (run!.tool_calls.length > 0 || run!.status === "completed");
  return (
    <div className={`chat-row ${message.role}`}>
      <div className={`chat-bubble ${message.role}${failed ? " failed" : ""}${hasInfo ? " has-info" : ""}`}>
        {failed && <ExclamationCircleOutlined style={{ marginRight: 6 }} />}
        <span style={{ whiteSpace: "pre-wrap" }}>{message.content}</span>
        {hasInfo && run && (
          <Popover content={<RunDetails calls={run.tool_calls} />} trigger={["hover", "click"]} placement="topRight" arrow={false}>
            <button type="button" className="chat-info-btn" aria-label="Ver cómo se obtuvo la respuesta">
              <InfoCircleOutlined />
            </button>
          </Popover>
        )}
      </div>
      {run && run.ungrounded_figures.length > 0 && (
        <Alert
          className="chat-note"
          type="warning"
          showIcon
          message={`Cifras sin respaldo en los datos: ${run.ungrounded_figures.map((value) => formatDecimal(value)).join(", ")}. No las tomes como válidas.`}
        />
      )}
    </div>
  );
}

interface Props {
  open: boolean;
  onClose: () => void;
  chat: ChatState;
}

export function ChatDrawer({ open, onClose, chat }: Props) {
  const [text, setText] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [chat.messages, chat.pending, open]);

  const submit = (value: string) => {
    const clean = value.trim();
    if (!clean || chat.pending) return;
    setText("");
    void chat.send(clean);
  };

  return (
    <Drawer
      title="Asistente del clima"
      open={open}
      onClose={onClose}
      size={window.innerWidth < 600 ? window.innerWidth : 480}
      extra={
        <Button size="small" icon={<PlusOutlined />} onClick={chat.reset} disabled={chat.pending || chat.messages.length === 0}>
          Nueva
        </Button>
      }
      styles={{ body: { display: "flex", flexDirection: "column", padding: 0 } }}
    >
      <div className="chat-list" aria-live="polite">
        {chat.loading ? (
          <Skeleton active paragraph={{ rows: 4 }} />
        ) : chat.messages.length === 0 ? (
          <div className="chat-empty">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <span>
                  Pregunta por las lecturas de clima guardadas{" "}
                  <Popover content="Respondo solo con las lecturas de la base de datos y muestro qué herramientas usé." trigger={["hover", "click"]} arrow={false}>
                    <button type="button" className="chat-info-inline" aria-label="Cómo responde el asistente">
                      <InfoCircleOutlined />
                    </button>
                  </Popover>
                </span>
              }
            />
            <Space direction="vertical" style={{ width: "100%", marginTop: 12 }}>
              {EXAMPLES.map((example) => (
                <Button key={example} block style={{ whiteSpace: "normal", height: "auto", textAlign: "left", padding: "6px 12px" }} onClick={() => submit(example)}>
                  {example}
                </Button>
              ))}
            </Space>
          </div>
        ) : (
          chat.messages.map((message) => <Bubble key={message.id} message={message} />)
        )}
        {chat.pending && (
          <div className="chat-row assistant" role="status">
            <div className="chat-bubble assistant chat-typing">Consultando los datos…</div>
          </div>
        )}
        {chat.error && <Alert type="error" showIcon message={chat.error} />}
        <div ref={endRef} />
      </div>

      <form
        className="chat-input"
        onSubmit={(event) => {
          event.preventDefault();
          submit(text);
        }}
      >
        <Input.TextArea
          value={text}
          onChange={(event) => setText(event.target.value)}
          onPressEnter={(event) => {
            if (!event.shiftKey) {
              event.preventDefault();
              submit(text);
            }
          }}
          maxLength={MAX_CHARS}
          autoSize={{ minRows: 1, maxRows: 4 }}
          placeholder="Escribe tu pregunta"
          aria-label="Pregunta para el asistente"
          disabled={chat.pending}
        />
        <Button type="primary" htmlType="submit" icon={<SendOutlined />} loading={chat.pending} disabled={!text.trim()} aria-label="Enviar" />
      </form>
    </Drawer>
  );
}
