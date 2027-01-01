/** What was typed and picked but not sent, per chat. */
export interface Draft {
  text: string;
  files: File[];
}
export const NO_DRAFT: Draft = { text: "", files: [] };
const drafts = new Map<string, Draft>();

export const draftOf = (chat: string) => drafts.get(chat) ?? NO_DRAFT;
export function keepDraft(chat: string, draft: Draft) {
  if (draft.text || draft.files.length) drafts.set(chat, draft);
  else drafts.delete(chat);
}
export const hasDrafts = () => drafts.size > 0;
