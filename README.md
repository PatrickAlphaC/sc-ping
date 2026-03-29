# sc-ping

Security Council signing coordinator via Signal. Polls for new tasks (GitHub for Optimism, onchain governor for ZKSync), pings signers via Signal DMs, collects hex signatures, and sends reminders on a cron schedule.

## Requirements

- **Python 3.13+**
- **[uv](https://docs.astral.sh/uv/)** — Python package manager
- **[signal-cli](https://github.com/AsamK/signal-cli)** — Signal messenger CLI (requires Java)
- **A Twilio account** — for a dedicated phone number to register with Signal
- **[zkgov-check.sh](https://github.com/Cyfrin/zksync-upgrade-verification)** — (optional) for ZKSync upgrade details

## Setup

### 1. Install dependencies

```bash
# uv (if you don't have it)
curl -LsSf https://astral.sh/uv/install.sh | sh

# signal-cli (requires Java)
brew install signal-cli

# Clone and install sc-ping
git clone <this-repo>
cd sc-ping
uv sync
```

### 2. Get a Twilio phone number

1. Sign up at [twilio.com](https://www.twilio.com/)
2. Go to **Phone Numbers > Buy a number**
3. Buy a **local** number (any area code) with **SMS** capability

**Do not use a toll-free number** (800, 855, 888, etc.) — Signal often rejects these during registration.

You do **not** need to complete A2P 10DLC registration, toll-free verification, or any messaging compliance steps. The number is only used as an identity for Signal — all messaging goes through Signal's protocol, not Twilio SMS.

### 3. Register the number with Signal

Solve a CAPTCHA at https://signalcaptchas.org/registration/generate.html. After solving, an "Open Signal" link appears.

![Signal CAPTCHA](docs/images/captcha.png)

Your browser may show a pop-up asking to open Signal — hit **Cancel**. Then **right-click** the "Open Signal" link and copy the URL. It will start with `signalcaptcha://signal-hcaptcha...`.

Run registration immediately (the token expires in ~2 minutes):

```bash
signal-cli -a +1YOURNUMBER register --captcha "signalcaptcha://signal-hcaptcha.xxxxx..."
```

Check **Twilio Console > Monitor > Logs > Messaging** for the incoming verification SMS from Signal, then verify:

```bash
signal-cli -a +1YOURNUMBER verify 123456
```

Set a profile name (so recipients see "SC-Ping Bot" instead of a blank name):

```bash
signal-cli -a +1YOURNUMBER updateProfile --given-name "SC-Ping" --family-name "Bot"
```

Test it:

```bash
signal-cli -a +1YOURNUMBER send -m "Hello from sc-ping" +YOURPERSONALNUMBER
```

### 4. Configure sc-ping

```bash
uv sync
uv run sc-ping init
```

Or manually create `~/.sc-ping/config.toml`:

```toml
signal_account = "+1YOURNUMBER"
reminder_hours = 24

[[councils]]
name = "optimism"
type = "optimism"
repo = "ethereum-optimism/superchain-ops"
tasks_path = "src/tasks/eth"

[[councils]]
name = "zksync"
type = "zksync"
governor = "0x76705327e682f2d96943280d99464ab61219e34f"
rpc_url = "https://mainnet.era.zksync.io"
zkgov_check_path = "/path/to/zkgov-check.sh"
```

### 5. Add signers

```bash
uv run sc-ping -c optimism signer add alice @alice.01
uv run sc-ping -c optimism signer add bob @bob.42 --address 0xabc...
```

## Usage

```bash
# Sync tasks from GitHub / onchain governor
sc-ping -c optimism sync
sc-ping -c zksync sync

# Set deadlines
sc-ping -c optimism task deadline 045-upgrade 2026-04-15

# Ping unsigned signers
sc-ping -c optimism ping 049-arena-z-fee-vault-update
sc-ping -c optimism ping 049-arena-z-fee-vault-update --dry-run

# Check signing status
sc-ping status
sc-ping -c optimism status 045-upgrade

# Receive signatures from Signal inbox
sc-ping receive

# Remind all unsigned signers across all councils
sc-ping remind
sc-ping remind --dry-run

# ZKSync: show upgrade details via zkgov-check.sh
sc-ping -c zksync details <proposal_id>
sc-ping -c zksync details <proposal_id> --zkgov-command get-eth-id

# List councils / signers / tasks
sc-ping councils
sc-ping -c optimism signers
sc-ping -c optimism tasks
```

## Cron

Run on a schedule to auto-receive signatures and send reminders:

```bash
*/30 * * * * cd /path/to/sc-ping && uv run sc-ping receive && uv run sc-ping remind
```

## Dev Container

A devcontainer is included with Java (for signal-cli), uv, and Python 3.13. Code is copied into the container (non-mounted).

## Contributing

This project was built with [Claude Code](https://claude.ai/claude-code). To make changes or add features, run Claude Code in this repo — it has full context on the codebase and can help with things like:

- Adding new council types
- Changing the reminder logic
- Improving signature parsing
- Adding new CLI commands
- Deploying to the cloud

```bash
claude
```
