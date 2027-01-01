import { useState } from "react";
import { send } from "@/features/data/actions";
import { type Draft, draftOf, keepDraft, NO_DRAFT } from "@/features/data/drafts";
import { toast } from "@/features/shell/app-store";

const MOST_FILES = 10;
const BIGGEST = 25 * 1024 * 1024;

const isSame = (a: File, b: File) => a.name === b.name && a.size === b.size;

/** The message that is being written. It stays in the field until the server has it. */
export function useLetter(id: string) {
  const [draft, setDraft] = useState(() => draftOf(id));
  const [isSending, setSending] = useState(false);
  const { text, files } = draft;

  function change(next: Draft) {
    setDraft(next);
    keepDraft(id, next);
  }
  function addFiles(picked: File[]) {
    const small = picked.filter((file) => file.size <= BIGGEST);
    const fresh = small.filter((file) => !files.some((known) => isSame(file, known)));
    const all = [...files, ...fresh];
    if (small.length < picked.length) toast("A file can be 25 MB at most");
    else if (all.length > MOST_FILES) toast("10 files at most in one message");
    change({ text, files: all.slice(0, MOST_FILES) });
  }
  async function submit() {
    setSending(true);
    if (await send(id, text.trim(), files)) change(NO_DRAFT);
    setSending(false);
  }
  return {
    text,
    files,
    isSending,
    isFull: text.trim() !== "" || files.length > 0,
    write: (value: string) => change({ text: value, files }),
    addFiles,
    dropFile: (file: File) => change({ text, files: files.filter((f) => f !== file) }),
    submit,
  };
}
