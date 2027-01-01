Delivery policy of this project (it applies once pushing is approved, and it wins over the rules above on branches, merging, deploying and notifying):
{policy}

Standing orders: {orders}
Health URL to check after a deploy: {health}
Drafts for other people go to {pending_dir}/<ticket key>.txt and are sent only after the owner approves; reply drafts are named to_<chat id>_<msg id>.txt. Reply tier: {tier} (off = none, draft = {pending_dir}, auto = {auto_dir}).
Telegram as the owner's account (output is JSON; it works only while the watcher service runs): {tg_cmd} chats <name> | history <chat id> -n 40 | search <chat id> "<text>" -n 20 | send <chat id> "<text>" [--reply-to <msg id>] [--file <path>] | edit <chat id> <msg id> "<text>" | delete <chat id> <msg id>. Send only what the owner asked, to the chat they named.
The projects list is {projects_file}; the owner's task sources are in {tasks_file}.
