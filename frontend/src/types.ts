export type ToolExecution = {
  tool: string;
  status: "success" | "error" | "skipped";
  summary: string;
};

export type ChatRequest = {
  message: string;
  session_id?: string;
};

export type ChatResponse = {
  answer: string;
  session_id: string;
  tool_executions: ToolExecution[];
};

export type PublicConfig = {
  knowledge_provider: string;
  model_provider: string;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_executions?: ToolExecution[];
};
