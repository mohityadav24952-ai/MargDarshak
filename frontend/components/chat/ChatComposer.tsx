"use client";
import { useState } from "react";
import { Button, Label, TextArea, TextField } from "react-aria-components";

export function ChatComposer({ onSend, busy, placeholder }: { onSend: (t: string) => void; busy: boolean; placeholder: string }) {
  const [text, setText] = useState("");
  const send = () => {
    const t = text.trim();
    if (!t || busy) return;
    onSend(t);
    setText("");
  };
  return (
    <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
      <TextField value={text} onChange={setText} maxLength={1000} className="grow">
        <Label className="sr-only">Message</Label>
        <TextArea
          rows={2}
          placeholder={placeholder}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          className="w-full rounded-[var(--radius-sm)] border border-line bg-surface px-3 py-2"
        />
      </TextField>
      <Button type="submit" isDisabled={busy || !text.trim()} className="rounded-[var(--radius-sm)] bg-teal px-3 py-2 text-surface disabled:opacity-50">
        {busy ? "Sending…" : "Send"}
      </Button>
    </form>
  );
}
