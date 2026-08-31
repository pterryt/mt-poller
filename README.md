# MCP Transmission Watcher

This small program watches the Atomic Mass Games Marvel: Crisis Protocol
transmissions page. When a new transmission appears, it posts a message and a
link in your Discord channel.

It is designed to run on a Windows home computer. It uses only Python's built-
in tools, so there are no extra packages to install.

## How Discord connects

You do not need a Discord bot. Discord has a feature called an incoming
webhook. A webhook is a private URL that lets this program post messages to one
channel.

Treat that URL like a password. The real URL belongs only in `config.json`,
which Git is configured to ignore. Never paste it into GitHub, a screenshot, or
an issue report.

## Windows setup

### 1. Install Python

1. Download Python 3 from <https://www.python.org/downloads/windows/>.
2. Open the installer.
3. On the first installer screen, select **Add python.exe to PATH**.
4. Complete the installation.

If Python is already installed, you can skip this step.

### 2. Download this project

On the GitHub project page:

1. Select the green **Code** button.
2. Select **Download ZIP**.
3. Open the downloaded ZIP file.
4. Extract the folder somewhere permanent, such as Documents.

Do not run the program from inside the ZIP file.

### 3. Create a Discord webhook

You need permission to manage webhooks in the Discord channel.

1. Open Discord and go to the server and channel for the notifications.
2. Select **Edit Channel**, then **Integrations**.
3. Select **Webhooks**, then **New Webhook**.
4. Give it a name such as `MCP Transmission Watcher`.
5. Make sure it points to the correct channel.
6. Select **Copy Webhook URL**.

The copied URL is the only Discord credential this program needs.

### 4. Create your private config file

1. In the extracted project folder, find `config.example.json`.
2. Make a copy of it in the same folder.
3. Rename the copy to `config.json`.
4. Open `config.json` in Notepad.
5. Replace `PASTE_YOUR_DISCORD_WEBHOOK_URL_HERE` with the URL copied from
   Discord. Keep the quotation marks around it.
6. Save and close the file.

It should look similar to this, but with your real private URL:

```json
{
  "discord_webhook_url": "https://discord.com/api/webhooks/example/example",
  "poll_interval_minutes": 10
}
```

The interval controls how often the site is checked. Ten minutes is a good
default.

### 5. Test Discord

1. Click the Windows Start button and type `Command Prompt`.
2. Open Command Prompt.
3. Type `cd `, including the space after it.
4. Drag the extracted project folder into the Command Prompt window.
5. Press Enter.
6. Run this command:

```bat
py -3 poller.py --test
```

You should see a test message in the selected Discord channel. If Windows says
that `py` is not recognized, try this instead:

```bat
python poller.py --test
```

### 6. Run the watcher

Double-click `run.bat` in the project folder. A black window will stay open and
show each check. Keep that window open and keep the computer awake and
connected to the internet.

On its first normal run, the watcher records the newest existing transmission.
It does not post all the old transmissions. Future transmissions are posted to
Discord.

To stop it, close the black window or press **Ctrl+C** inside it.

## Updating the watcher

If you download a newer copy later, keep your existing `config.json`. You may
also keep `state.json`, which remembers the last transmission already handled.
Neither file should be uploaded to GitHub.

## Troubleshooting

The black window prints errors with a date and time. Copy the full `ERROR` line
when asking for help, but do not share `config.json` or the webhook URL.

Common messages:

- `config.json was not found`: complete step 4 and check the file name.
- `The configured URL does not look like a Discord webhook URL`: copy the
  webhook URL from Discord again and paste it into `config.json`.
- `Discord returned HTTP 401` or `404`: the webhook URL was deleted, changed,
  or copied incorrectly. Create or copy it again.
- `Discord returned HTTP 403`: the webhook no longer has permission to post in
  that channel.
- `Could not connect`: check the internet connection and try again.
- `state.json is damaged`: delete only `state.json` and restart the watcher.

For a single website check that exits afterward, run:

```bat
py -3 poller.py --once
```

## Files created on your computer

- `config.json` contains the private Discord webhook URL.
- `state.json` remembers the last transmission handled.

Both files are excluded by `.gitignore`. The program never sends the webhook
URL anywhere except Discord.
