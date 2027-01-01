import type { ReactNode } from "react";

const INLINE =
  /(`[^`\n]+`)|\*\*(.+?)\*\*|\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<>()]+[^\s<>().,;:!?])/g;

/** Bold, code and web links. Everything else stays text, so an answer can never add HTML. */
function inline(text: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let end = 0;
  for (const found of text.matchAll(INLINE)) {
    const [whole, code, bold, label, url, bare] = found;
    parts.push(text.slice(end, found.index));
    const key = found.index;
    if (code) parts.push(<code key={key}>{code.slice(1, -1)}</code>);
    else if (bold) parts.push(<b key={key}>{inline(bold)}</b>);
    else {
      parts.push(
        <a key={key} href={url ?? bare} target="_blank" rel="noopener noreferrer">
          {label ?? bare}
        </a>,
      );
    }
    end = key + whole.length;
  }
  parts.push(text.slice(end));
  return parts;
}

const BULLET = /^\s*[-*•]\s+/;
const NUMBER = /^\s*\d+[.)]\s+/;
const HEADING = /^#{1,6}\s+/;
const FENCE = /^\s*```/;
const isBlock = (line: string) =>
  [BULLET, NUMBER, HEADING, FENCE].some((mark) => mark.test(line)) || !line.trim();

/** The small part of Markdown that answers use. */
export function Markdown({ text }: { text: string }) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let at = 0;
  function take(fits: (line: string) => boolean) {
    const from = at;
    while (at < lines.length && fits(lines[at]!)) at++;
    return lines.slice(from, at);
  }
  while (at < lines.length) {
    const line = lines[at]!;
    const key = at;
    if (!line.trim()) at++;
    else if (FENCE.test(line)) {
      at++;
      const code = take((l) => !FENCE.test(l)).join("\n");
      at++;
      blocks.push(<pre key={key}>{code}</pre>);
    } else if (HEADING.test(line)) {
      at++;
      blocks.push(<h3 key={key}>{inline(line.replace(HEADING, ""))}</h3>);
    } else if (BULLET.test(line) || NUMBER.test(line)) {
      const mark = BULLET.test(line) ? BULLET : NUMBER;
      const items = take((l) => mark.test(l));
      const List = mark === BULLET ? "ul" : "ol";
      blocks.push(
        <List key={key}>
          {items.map((item, i) => (
            <li key={i}>{inline(item.replace(mark, ""))}</li>
          ))}
        </List>,
      );
    } else {
      const first = lines[at++]!;
      const rest = take((l) => !isBlock(l));
      blocks.push(<p key={key}>{inline([first, ...rest].join("\n"))}</p>);
    }
  }
  return <>{blocks}</>;
}
