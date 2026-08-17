import type { ChatMessage } from "../types";
import { ToolExecutionList } from "./ToolExecution";

type MessageProps = {
  message: ChatMessage;
};

export function Message({ message }: MessageProps) {
  const isUser = message.role === "user";
  return (
    <article
      className={`message ${isUser ? "message-user" : "message-assistant"}`}
      aria-label={isUser ? "User message" : "Assistant message"}
    >
      <header className="message-role">{isUser ? "You" : "Assistant"}</header>
      <p className="message-content">{message.content}</p>
      {!isUser && message.tool_executions && message.tool_executions.length > 0 && (
        <ToolExecutionList executions={message.tool_executions} />
      )}
    </article>
  );
}
