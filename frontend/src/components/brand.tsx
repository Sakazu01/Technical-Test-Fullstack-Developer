import { Icon } from "@/components/icon";

export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark">
        <Icon name="board" width={21} height={21} />
      </span>
      <span>Task Management</span>
    </div>
  );
}
