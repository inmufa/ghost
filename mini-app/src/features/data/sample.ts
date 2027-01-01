/** Sample data for the design. The API takes its place later. */
import type { Device, Limit, Message, Need, Task } from "@/features/data/types";

const MIN = 60_000;
const HOUR = 60 * MIN;
const now = Date.now();
let next = 0;
const say = (from: Message["from"], ago: number, text: string, more: Partial<Message> = {}) => ({
  id: `m${String(next++)}`,
  from,
  text,
  at: now - ago,
  ...more,
});

const task = (id: string, name: string, folder: string, more: Partial<Task> = {}): Task => ({
  id,
  name,
  folder,
  isWorking: false,
  step: "",
  startedAt: 0,
  model: "sonnet",
  messages: [],
  ...more,
});

export const TASKS: Task[] = [
  task("ghost", "Ghost", "All projects", {
    model: "opus",
    messages: [
      say("me", 52 * MIN, "what is going on today"),
      say(
        "ghost",
        51 * MIN,
        "Two tasks are running and four things wait for you.\n\n- **Landing page** is fixing the order form\n- **Price update** is reading the supplier list\n- **Invoice export** is done and ready to push",
      ),
      say("me", 20 * MIN, "tell the landing page to keep the old phone number in the footer"),
      say("ghost", 20 * MIN, "Passed on. It will keep the old number and check both languages.", {
        details:
          "Sent to **Landing page** as an extra instruction. The run was not stopped, it reads the note at its next step.",
      }),
      say("me", 6 * MIN, "how much of the limit is left?"),
      say(
        "ghost",
        6 * MIN,
        "**72%** of the 5-hour limit is left, and it starts over at 16:00. The week is at 52%.",
      ),
    ],
  }),
  task("landing", "Landing page", "coffee-shop", {
    isWorking: true,
    step: "Checking the form on a small phone",
    startedAt: now - 4 * MIN,
    messages: [
      say("me", 31 * MIN, "the order form does not send on iphone, fix it", {
        files: ["Screenshot.png"],
      }),
      say(
        "ghost",
        24 * MIN,
        "Found it. The button waited for a check that Safari never finishes. I fixed it and the form sends now.",
        {
          details:
            "### What changed\n- The check has a 3 second limit\n- The button shows that it is sending\n- A failed order keeps what was typed\n\n### Checked\n- iPhone and Android sizes\n- All **48** tests pass\n\n```\nform.ts      +18 -6\nbutton.tsx   +7  -2\n```",
        },
      ),
      say("me", 4 * MIN, "good, check the small phones too"),
    ],
  }),
  task("invoice", "Invoice export", "billing", {
    messages: [
      say("me", 2 * HOUR, "add a PDF export to the invoices page"),
      say(
        "ghost",
        74 * MIN,
        "The export works. Each invoice has a button, and the list can be exported as one file.\n\nIt is saved on a branch and waits for your push.",
        {
          details:
            "Long invoices break between rows, never inside one. Checked with 1, 40 and 400 rows.",
        },
      ),
    ],
  }),
  task("prices", "Price update", "warehouse", {
    isWorking: true,
    step: "Reading the supplier list, 340 of 900",
    startedAt: now - 11 * MIN,
    messages: [
      say("me", 11 * MIN, "compare our prices with the new supplier list and show what changed"),
    ],
  }),
  task("replies", "Team replies", "support", {
    messages: [
      say("me", 3 * HOUR, "answer Dana about the login problem"),
      say("ghost", 3 * HOUR - 4 * MIN, "I wrote an answer. Read it before it goes out."),
    ],
  }),
  task("backup", "Nightly backup", "server", {
    messages: [
      say("me", 27 * HOUR, "make sure the backup really works"),
      say(
        "ghost",
        26 * HOUR,
        "It works. I restored last night's copy on the side and compared it, nothing is missing.",
      ),
    ],
  }),
  task("slides", "Slides for Friday", "talks", {
    messages: [
      say("me", 50 * HOUR, "make 8 slides about the new bot"),
      say("ghost", 49 * HOUR, "Eight slides are ready, with notes for the speaker."),
    ],
  }),
];

export const NEEDS: Need[] = [
  {
    id: "n1",
    kind: "question",
    task: "landing",
    at: now - 2 * MIN,
    title: "Some phones are narrower than the form. What should I do there?",
    options: ["Stack the fields", "Make the text smaller"],
  },
  {
    id: "n2",
    kind: "push",
    task: "invoice",
    at: now - 74 * MIN,
    title: "Push 3 changes to GitHub",
    changes: ["PDF export for one invoice", "Export the whole list", "Tests for long invoices"],
  },
  {
    id: "n3",
    kind: "draft",
    task: "replies",
    at: now - 3 * HOUR,
    title: "A message to Dana",
    to: "Dana",
    text: "Hi Dana, the login works again. Please sign out once and sign in, then it stays. Tell me if it comes back.",
  },
  {
    id: "n4",
    kind: "suggestion",
    task: "backup",
    at: now - 5 * HOUR,
    title: "Add a message when a backup fails, so you don't have to check it.",
  },
];

export const LIMITS: Limit[] = [
  { id: "short", name: "5 hours", used: 28, resets: "Starts over at 16:00" },
  { id: "week", name: "Week", used: 52, resets: "Starts over on Monday" },
];

export const DEVICES: Device[] = [
  { id: "d1", name: "Telegram on iPhone", seen: "Now", isThis: true },
  { id: "d2", name: "Chrome on Mac", seen: "Today, 10:12" },
];

export const PROJECTS = ["coffee-shop", "billing", "warehouse", "support"];

/** What a sample run says while it "works", and the answer it ends with. */
export const STEPS = ["Reading your message", "Looking at the project", "Writing the answer"];
export const ANSWER =
  "Done. This is a sample answer, so nothing really happened. Once the app is connected, the real one stands here.";
