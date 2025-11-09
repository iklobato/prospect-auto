# LinkedIn Automation Script

Automated LinkedIn outreach system that generates personalized messages based on prospect profiles and recent activity using Ollama (local AI).

---

## Features

- **Automated prospect discovery** from LinkedIn Sales Navigator searches
- **Profile scraping** including job experiences and skills
- **Activity extraction** of recent posts for context
- **AI-powered message generation** using Ollama (local AI models)
- **Safety features** - rate limiting, confirmation prompts, data persistence
- **Customizable** - adjust number of prospects, models, and prompts

---

## Prerequisites

### Required Services

1. **PhantomBuster Account** (Pro plan recommended - $59-199/month)
2. **LinkedIn Sales Navigator** (recommended - $99/month)
3. **Python 3.7+**
4. **Ollama** (Free, runs locally)
   - Ollama installed on your machine
   - Cost: Free (uses your hardware)
   - Requires decent GPU for good performance
   - Llama 3 8B runs well on 16GB RAM

---

## Installation

### Step 1: Install Python Dependencies

```bash
pip install requests
```

### Step 2: Install Ollama

**macOS/Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Windows:**
Download from https://ollama.com/download

**Pull a model:**
```bash
ollama pull llama3
```

Or use other models:
```bash
ollama pull mistral
ollama pull llama3.1
ollama pull qwen2.5
```

### Step 3: Start Ollama Service

Make sure Ollama is running before using the script:

```bash
ollama serve
```

Keep this running in a separate terminal.

### Step 4: Setup PhantomBuster Agents

1. Log in to [PhantomBuster](https://phantombuster.com)
2. Install these 4 agents from the store:
   - **LinkedIn Search Export**
   - **LinkedIn Profile Scraper**
   - **LinkedIn Activity Extractor**
   - **LinkedIn Outreach Flow**

3. Get each agent's ID:
   - Click on the agent
   - Copy the ID from the URL: `phantombuster.com/agent/[AGENT_ID]/...`

### Step 5: Get Your LinkedIn Session Cookie

1. Open LinkedIn in your browser and log in
2. Press F12 to open Developer Tools
3. Go to **Application** (Chrome) or **Storage** (Firefox) tab
4. Navigate to **Cookies** > **https://www.linkedin.com**
5. Find the cookie named `li_at`
6. Copy its **Value** (this is your session cookie)

### Step 6: Get Your PhantomBuster API Key

1. Go to PhantomBuster dashboard
2. Click your profile icon (top-right)
3. Select **Workspace settings**
4. Click **Add API key**
5. Copy and save the key (shown only once)

### Step 7: Create Your LinkedIn Search

1. Go to LinkedIn Sales Navigator
2. Apply your filters:
   - **Company headcount:** 11-50, 51-200
   - **Geography:** United States
   - **Seniority level:** Owner, CXO
   - **Function:** Entrepreneurship, Engineering
   - **Spotlights:** Posted on LinkedIn in last 30 days
3. Copy the full URL from your browser address bar

---

## Configuration

### Environment Variables

Create a `.env` file using the provided `env.template` file:

```bash
cp env.template .env
```

Then edit `.env` with your values, or export these variables:

#### Required Variables

```bash
export PHANTOMBUSTER_API_KEY="your_phantombuster_api_key"
export LINKEDIN_SESSION_COOKIE="your_li_at_cookie_value"
export LINKEDIN_SEARCH_URL="your_sales_navigator_search_url"

export SEARCH_AGENT_ID="your_search_agent_id"
export PROFILE_AGENT_ID="your_profile_scraper_agent_id"
export ACTIVITY_AGENT_ID="your_activity_extractor_agent_id"
export OUTREACH_AGENT_ID="your_outreach_agent_id"
```

#### Ollama Configuration

```bash
export OLLAMA_BASE_URL="http://localhost:11434"
export OLLAMA_MODEL="llama3"
```

**Available Ollama Models:**
- `llama3` - Meta's Llama 3 (8B) ✅ Recommended
- `llama3.1` - Latest Llama version
- `mistral` - Mistral AI's model
- `qwen2.5` - Alibaba's Qwen model
- `phi3` - Microsoft's compact model

**Note:** Make sure Ollama is running before using the script:
```bash
ollama serve
```

#### Optional Variables


```bash
export MAX_PROSPECTS="10"
```

Controls how many prospects to process (default: 10).

---

## Usage

### Basic Usage

```bash
python app.py
```

### Example Configuration File

Copy the template and edit with your values:

```bash
cp env.template .env
```

Example `.env` file:

```bash
PHANTOMBUSTER_API_KEY="pb_abc123..."
LINKEDIN_SESSION_COOKIE="AQEDATxxxxx..."
LINKEDIN_SEARCH_URL="https://www.linkedin.com/sales/search/people?query=..."

SEARCH_AGENT_ID="1234567"
PROFILE_AGENT_ID="2345678"
ACTIVITY_AGENT_ID="3456789"
OUTREACH_AGENT_ID="4567890"

OLLAMA_BASE_URL="http://localhost:11434"
OLLAMA_MODEL="llama3"

MAX_PROSPECTS="10"
```

### Loading Environment Variables

**Option 1: Using source (Linux/macOS)**
```bash
source .env
python app.py
```

**Option 2: Using export**
```bash
export $(cat .env | xargs)
python app.py
```

**Option 3: Using python-dotenv**
```bash
pip install python-dotenv
```

Add to script:
```python
from dotenv import load_dotenv
load_dotenv('.env')
```

---

## How It Works

### Workflow

1. **Search Phase**
   - Uses LinkedIn Search Export agent
   - Retrieves list of profile URLs matching your criteria
   - Downloads CSV with prospect data

2. **Enrichment Phase**
   - For each prospect (up to MAX_PROSPECTS):
     - Scrapes full profile (experiences, skills, education)
     - Extracts last 3 posts for context
     - Waits 2 seconds between requests (rate limiting)

3. **Generation Phase**
   - Sends profile + posts data to Ollama
   - Generates personalized message under 300 characters
   - References specific details from profile/posts
   - Connects to BRAMPE's value proposition

4. **Outreach Phase**
   - Saves all messages to `prospects_with_messages.json`
   - Asks for confirmation
   - Sends connection requests with personalized messages

### Output

The script creates `prospects_with_messages.json`:

```json
[
  {
    "profileUrl": "https://linkedin.com/in/johndoe",
    "message": "Hi John, saw your post about scaling your eng team. At BRAMPE, we help startups like yours deploy elite LATAM devs in 15 days. Let's connect!",
    "name": "John",
    "title": "CEO at TechStartup",
    "company": "TechStartup"
  }
]
```

---

## Customization

### Change Number of Prospects

Set environment variable:
```bash
export MAX_PROSPECTS="50"
```

Or edit the script default:
```python
max_prospects = int(os.getenv('MAX_PROSPECTS', '10'))
```

### Customize Message Template

Edit the `prompt` variable in the `generate_message()` function:

```python
prompt = f"""You are an expert sales development representative for BRAMPE...

[Customize this prompt to change message style, tone, or content]
"""
```

### Adjust Rate Limiting

Modify the sleep duration in `main()`:

```python
time.sleep(2)  # Change to 3, 5, etc. for slower rate
```

### Switch Ollama Model

```bash
export OLLAMA_MODEL="llama3.1"
python app.py
```

---

## Troubleshooting

### Error: "Missing required environment variables"

**Solution:** Check that all required variables are set:
```bash
echo $PHANTOMBUSTER_API_KEY
echo $LINKEDIN_SESSION_COOKIE
echo $LINKEDIN_SEARCH_URL
```

### Error: "Failed to get prospect list"

**Causes:**
- Invalid LinkedIn session cookie
- Wrong Search Agent ID
- Invalid search URL

**Solution:**
1. Get a fresh `li_at` cookie from LinkedIn
2. Verify your Search Agent ID is correct
3. Make sure search URL is from Sales Navigator (not regular LinkedIn)

### Error: "Connection refused" (Ollama)

**Cause:** Ollama is not running

**Solution:**
```bash
ollama serve
```

Keep this running in a separate terminal.

### Error: "Model not found" (Ollama)

**Cause:** Model not downloaded

**Solution:**
```bash
ollama pull llama3
```

### Messages are too generic

**Solution 1:** Use a better model
```bash
export OLLAMA_MODEL="llama3.1"
ollama pull llama3.1
```

**Solution 2:** Improve the prompt in `generate_message()` function

**Solution 3:** Ensure profiles have recent posts (use Spotlights filter)

### LinkedIn account restricted

**Cause:** Too many requests too quickly

**Solution:**
1. Reduce MAX_PROSPECTS to 5-10
2. Increase sleep time to 5 seconds
3. Don't exceed 50 requests per day
4. Use a dedicated LinkedIn account for automation

---

## Cost Analysis

### PhantomBuster Costs

| Plan | Price | Execution Time | Best For |
|------|-------|----------------|----------|
| Starter | $59/month | 20 hours | Testing (10-20 prospects/day) |
| Pro | $139/month | 80 hours | Regular use (50-100 prospects/day) |
| Team | $199/month | 200 hours | Heavy use (100+ prospects/day) |

### LLM Costs

**Ollama:**
- Free (uses your hardware)
- Requires decent GPU for good performance
- Llama 3 8B runs well on 16GB RAM

### Total Monthly Cost

**Setup:**
- PhantomBuster Starter: $59
- Ollama: Free
- LinkedIn Sales Navigator: $99
- **Total: $158/month**

For higher volume:
- PhantomBuster Pro: $139
- Ollama: Free
- LinkedIn Sales Navigator: $99
- **Total: $238/month**

---

## Best Practices

### Safety

1. **Start small** - Test with 5-10 prospects first
2. **Review messages** - Check `prospects_with_messages.json` before sending
3. **Respect limits** - Don't exceed 50-80 requests per day
4. **Use dedicated account** - Don't use your main LinkedIn account
5. **Monitor warnings** - Watch for LinkedIn security alerts

### Optimization

1. **Use Spotlights filter** - "Posted in last 30 days" for better context
2. **Narrow your search** - Quality over quantity
3. **Test different prompts** - A/B test message templates
4. **Track metrics** - Monitor acceptance and reply rates
5. **Iterate** - Refine based on what works

### Timing

- **Best days:** Tuesday-Thursday
- **Best times:** 8-10 AM or 12-1 PM (prospect's timezone)
- **Avoid:** Weekends and holidays
- **Frequency:** Run daily or every other day

---

## FAQ

**Q: Can I use this without Sales Navigator?**
A: Yes, but you'll get less precise targeting. Use regular LinkedIn search URLs.

**Q: How long does it take to process 100 prospects?**
A: ~10-15 minutes (with 2-second delays between requests).

**Q: Can I run this on a schedule?**
A: Yes, use cron (Linux/macOS) or Task Scheduler (Windows).

**Q: Is this safe? Will my account get banned?**
A: If you follow best practices (50-80 requests/day, rate limiting), risk is low. Use a dedicated account to be safe.

**Q: Can I customize the message for different industries?**
A: Yes, edit the prompt in `generate_message()` to include industry-specific language.

**Q: What if I want to send follow-up messages?**
A: Use PhantomBuster's LinkedIn Message Sender agent separately after connections are accepted.

---

## Support & Resources

- **PhantomBuster Docs:** https://hub.phantombuster.com/docs
- **Ollama Docs:** https://ollama.com/docs
- **LinkedIn Sales Navigator:** https://business.linkedin.com/sales-solutions

---

## License

MIT License - Use at your own risk. Ensure compliance with LinkedIn's Terms of Service.
