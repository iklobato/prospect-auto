# ============================================================================
# LinkedIn Prospect Automation Workflow - Makefile
# ============================================================================
#
# This Makefile provides commands to execute a complete LinkedIn prospecting
# workflow using Phantombuster API agents and Ollama LLM for message generation.
#
# WORKFLOW OVERVIEW:
# ------------------
# The workflow consists of 4 sequential steps that progressively enrich
# prospect data:
#
#   1. SEARCH STEP
#      - Launches Phantombuster Search Agent to find LinkedIn prospects
#        matching criteria (Founders, CEOs, CTOs in specific regions)
#      - Output: List of prospect profile URLs and basic info
#      - Saves to: DDMMYYYY/step1-search/output_HHMMSS.json
#
#   2. PROFILE STEP
#      - Launches Phantombuster Profile Agent to scrape detailed information
#        for each prospect (experience, education, skills, summary, etc.)
#      - Input: Automatically uses latest search output
#      - Output: Enriched profiles with comprehensive data
#      - Saves to: DDMMYYYY/step2-profile/output_HHMMSS.json
#
#   3. ACTIVITY STEP
#      - Launches Phantombuster Activity Agent to gather recent posts,
#        articles, and engagement metrics for each prospect
#      - Input: Automatically uses latest profile output
#      - Output: Profiles with activity data (posts, likes, comments, shares)
#      - Saves to: DDMMYYYY/step3-activity/output_HHMMSS.json
#
#   4. MESSAGES STEP
#      - Uses Ollama LLM to generate personalized connection request messages
#        based on prospect's profile and activity data
#      - Input: Automatically uses latest activity output
#      - Output: Profiles with personalized messages
#      - Saves to: DDMMYYYY/step4-messages/output_HHMMSS.json
#      - Optional: Can send messages via Phantombuster Outreach Agent (SEND=1)
#
# EXECUTION OPTIONS:
# ------------------
#   - Individual steps: Run each step independently
#   - Complete workflow: Run all steps sequentially (make all)
#   - Partial workflow: Start from any step and continue forward
#     (make from-profile, make from-activity, make from-messages)
#
# DATA FLOW:
# ----------
#   Each step automatically finds and uses the most recent output from the
#   previous step, creating a seamless pipeline. Output files are timestamped
#   to prevent overwrites, allowing multiple runs on the same day.
#
# ============================================================================

# Declare all targets as phony (not files) so Make always runs them
.PHONY: search profile activity messages all export merge help from-profile from-activity from-messages

# Display help message with all available commands and options
help:
	@echo "Available targets:"
	@echo "  make search        - Run search step to find prospects"
	@echo "  make profile       - Run profile enrichment step"
	@echo "  make activity      - Run activity extraction step"
	@echo "  make messages      - Run message generation step"
	@echo "  make all           - Run all steps sequentially"
	@echo "  make from-profile  - Run profile, activity, and messages steps"
	@echo "  make from-activity - Run activity and messages steps"
	@echo "  make from-messages - Run messages step only"
	@echo "  make export        - Export agent results to JSON"
	@echo "  make merge         - Merge all execution results from an agent"
	@echo ""
	@echo "Options:"
	@echo "  INPUT=<file>      - Specify input file for profile/activity/messages steps"
	@echo "  OUTPUT=<file>      - Specify output file"
	@echo "  AGENT_ID=<id>      - Specify agent ID for export/merge steps"
	@echo "  CONTAINER_ID=<id>  - Specify container ID for export step"
	@echo "  MODE=<all|finalized> - Container mode for merge (default: finalized)"
	@echo "  LIMIT=<number>     - Maximum containers to process for merge"
	@echo "  SEND=1             - Send messages after generation (messages step only)"

# Run the search step: launches Phantombuster search agent to find LinkedIn prospects
# Output: Saves prospect list to DDMMYYYY/step1-search/output_HHMMSS.json
search:
	uv run python app.py search $(if $(OUTPUT),--output $(OUTPUT))

# Run the profile enrichment step: scrapes detailed profile information for each prospect
# Input: Automatically uses latest search output, or specify with INPUT=<file>
# Output: Saves enriched profiles to DDMMYYYY/step2-profile/output_HHMMSS.json
profile:
	uv run python app.py profile $(if $(INPUT),--input $(INPUT)) $(if $(OUTPUT),--output $(OUTPUT))

# Run the activity extraction step: gathers recent posts and engagement data for each prospect
# Input: Automatically uses latest profile output, or specify with INPUT=<file>
# Output: Saves profiles with activity data to DDMMYYYY/step3-activity/output_HHMMSS.json
activity:
	uv run python app.py activity $(if $(INPUT),--input $(INPUT)) $(if $(OUTPUT),--output $(OUTPUT))

# Run the message generation step: creates personalized messages using Ollama LLM
# Input: Automatically uses latest activity output, or specify with INPUT=<file>
# Output: Saves profiles with messages to DDMMYYYY/step4-messages/output_HHMMSS.json
# SEND=1: Also sends connection requests via outreach agent
messages:
	uv run python app.py messages $(if $(INPUT),--input $(INPUT)) $(if $(OUTPUT),--output $(OUTPUT)) $(if $(SEND),--send)

# Run all steps sequentially: search -> profile -> activity -> messages
# This is the complete workflow from start to finish
# SEND=1: Also sends messages after generation
all:
	uv run python app.py all $(if $(SEND),--send)

# Run workflow starting from profile step: executes profile -> activity -> messages
# Useful when you already have search results and want to continue from enrichment
# Automatically chains outputs: profile output becomes activity input, activity output becomes messages input
from-profile:
	@echo "Running from profile step: profile -> activity -> messages"
	@$(MAKE) profile $(if $(INPUT),INPUT=$(INPUT)) $(if $(OUTPUT),OUTPUT=$(OUTPUT))
	@$(MAKE) activity $(if $(SEND),SEND=$(SEND))
	@$(MAKE) messages $(if $(SEND),SEND=$(SEND))

# Run workflow starting from activity step: executes activity -> messages
# Useful when you already have enriched profiles and want to add activity data and generate messages
# Automatically chains outputs: activity output becomes messages input
from-activity:
	@echo "Running from activity step: activity -> messages"
	@$(MAKE) activity $(if $(INPUT),INPUT=$(INPUT)) $(if $(OUTPUT),OUTPUT=$(OUTPUT))
	@$(MAKE) messages $(if $(SEND),SEND=$(SEND))

# Run only the messages step: generates personalized messages for existing profiles
# Useful when you want to regenerate messages without re-running previous steps
from-messages:
	@echo "Running messages step only"
	@$(MAKE) messages $(if $(INPUT),INPUT=$(INPUT)) $(if $(OUTPUT),OUTPUT=$(OUTPUT)) $(if $(SEND),SEND=$(SEND))

# Export agent results to JSON file: fetches data from a Phantombuster agent or container
# AGENT_ID: ID of the agent to fetch results from (defaults to SEARCH_AGENT_ID from env)
# CONTAINER_ID: Optional container ID to fetch specific execution results
# Output: Saves results to prospects.json (or specified OUTPUT file)
export:
	uv run python app.py export $(if $(AGENT_ID),--agent-id $(AGENT_ID)) $(if $(CONTAINER_ID),--container-id $(CONTAINER_ID)) $(if $(OUTPUT),--output $(OUTPUT))

# Merge all execution results: retrieves all containers for an agent and merges their results
# Fetches all execution runs using fetch-all-containers API, then retrieves result objects
# from each container and merges profiles, deduplicating by profileUrl
# AGENT_ID: ID of the agent to merge executions from (required)
# MODE: "all" returns all containers, "finalized" returns only completed ones (default: finalized)
# LIMIT: Maximum number of containers to process
# Output: Saves merged results to merged_results.json (or specified OUTPUT file)
merge:
	uv run python merge_executions.py --agent-id $(AGENT_ID) $(if $(OUTPUT),--output $(OUTPUT)) $(if $(MODE),--mode $(MODE)) $(if $(LIMIT),--limit $(LIMIT))

