import type { ToolExecution } from "../types";

type ToolExecutionProps = {
  executions: ToolExecution[];
};

export function ToolExecutionList({ executions }: ToolExecutionProps) {
  return (
    <details className="tool-executions">
      <summary>Tool executions ({executions.length})</summary>
      <ul>
        {executions.map((item, index) => (
          <li key={`${item.tool}-${index}`}>
            <strong>{item.tool}</strong>
            <span className={`status status-${item.status}`}>{item.status}</span>
            <span>{item.summary}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
