import { useEffect, useRef } from "react";

export function ErrorAlert({ message }: { message: string }) {
  const alert = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    alert.current?.scrollIntoView({ block: "nearest" });
  }, [message]);

  return <p className="form-error" role="alert" ref={alert}>{message}</p>;
}
