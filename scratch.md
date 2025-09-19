I would like for you to first get a comprehensive view of the outline of my project, essentially a quant trading system using Python and and a React frontend


I have 
    -Agents with multiple capabilities 
        -Orchestrator agent should be main interaction and delegate to other agents as needed. Currently using state graph would want make sure agents individually are able to peform taskss and return information  back to orchestrator 
        -Other agent should be able to perform their tool functions. 
        -Main chats are with the Orchestator for Discord and frontend however front end should also allow direct selection/interaction with the different agents 
    -Services 
        -Multiple backend services that should be running
            -Alerts, notifications,datab retrieval cleaning and storage 
        -Discord Service to get updates and allow interaction gated by IDS
            -Would like to introduce paper trading system describe below 
    -React frontend
        -Allows easy to use interaction with backend srevices and Agents
        -
    -Server 
        -Backend routes thaat can be used in the front end to achieve different goals 


And now that I think of it couldn't the agents also just make API calls for the backend capabilities that they don't inherently have ? At least the orcehstrator agents? Do we 
possibly need another agent that has direct access to the rules 

I would like to make sure I have a good set up with consistent logging so that I can run tests and scripts and get good feedback. 
The current tests folder has many different tests as so the scripts folder. 


I believe i have the pieces to set up and automated tradding system. The idea is that an agent can pull portfolio and subnet data (backfilling data if necessary) and make decisions about, how/when to make trades.

    I think I could benefit from the introduction of a  paper trading system as well. 

    The paper trading systems should use real TAO subnet alpha prices to allow uses to 'paper trade' money into the system.
        -Using a real US dollar amount to purchase TAO
        -Using real TAO and subnet alpha prices to purchase subnet alpha 
        -Have a  fake wallet that users can store amounts and use for paper trading.
    
    We should give agents the ability to paper trade based on different strategies and other parameters and allow the agents to compete for the best strategy. 
    
    The system should also be able to handle hypothetical past trades as in 
        If I bought 10 TAO two weeks ago and staked it in these subnets and applied X strategy for 2 weeks? Where could my profit have gone.
    
    It would also be interesting to have a way to come up with stratgies that would have maximized your gains based on the OHLC historic data that  can be found in the databases 
    
    The paper trading system should be able to be used VIA discord for all users in the currently used alerts channel. 
    

Please also review anywhere in the code that is using environment variables so that i can make sure .env contains the appropriate information. 

I would like to centralize the configruation as much as possible. Additionally reoganizing the project/folder structure to make sure it is modular and scalable.

    It would be nice to have flexbility to add systems agents and routes as needed and scale the project. 
    Not sure how i would achieve this or if it is possible via python by it would be nice to have a hot reload feature similar    


I also think the alerts system should rely on the database more/better for the alerts system that way when the system is shut down and restarted any new alerts are included.

Using env variables for default state is fine but  it is getting to be a cumbersome file.

The tests folder is currently too large and likely needs trimming. Tests and Scripts should be placed in new folders to differentiate from the current folders use for scripts and tests.




So now that I have a pretty comprehensive backend for a quant trading system using BIttnesor and subnetworks. I would like to come up with a system that will allow automatic execution of trades. 

I have different data sources that will give the proper price history for several subnets and I want to be able to use that information and allow and agent and system to perform auto trading. There should be different strategies enabled or available but the idea is that I would take gains and perform arbitrage trading and othr strategies to keep gaining more TAO via small trades here and there throughout subnets. 

I have several toosls in the tools folder and there are various databases that are available to make decisions and different agents that can be used to help make the decision. I would like for this system to be able to be run autoaatically completely hands off. I should be able to start and stop the system VIA discord and have a new different card for the automated trading system



I also think this would be a good time ot revisit and harden the rebalancing service/agent to make sure that it would be able to rebalance my portfolio. I should be able to get subnet price data (backfilling if necessary) and then be able to pass the data to agents to be able to make decisions and come up with strategy to rebalance the porfoltio. That way the automated process could also take advantage of this if necesssary.


Please generate tests that i can run myself and provide you the feedback from. 


We have added the autoamted trading system with notifications via discord ,it would be nice to have a Reat component as well so that we could see what actions the automated system sis going through and be able to enable/disable the system, I also think that it is great that it is default to dry run but i think I should be able to se the auto trader to use real TAO and realy system inside of discord and React. I wouldl ike to see the following in both systems  
    -Notifications of when the agent is taking activities 
    -Reasoning strategy behind activities
    -total number of trades 
    -decisions made 
    -The user should also be able to paused and discuss the straegy with an agent who could give more insight and depth
    -User should be able to adjust strategy agents/decisions via input 
    -Strategies should persist through restartts via database 
    -Endpoints to control all of the abnove 

IT would also be nice to make sure that we are able to see the returns from the automated system.
A user should also be able to spawn additional automated trader systems if they decsier. They should be able to pass in the TAO that they want automatically traded. So a use could specify that they want 1 TAO traded and suggest strategy for the agent to use, agent proposes straegy and starting trades and this is added o the automated trading system 

> Great idea. I’ve added a small but solid foundation to meet your “hands-off + observable + configurable” goals, plus tests you can run now. You can iterate on strategy depth and returns
  later without breaking contracts.

  What’s in place now

  - Multi‑instance manager + REST API
      - Manage multiple automated trader instances, persist configs, and log events.
      - Endpoints: list/create/start/stop/run-now/status/config/events/returns.
  - Event + config persistence
      - Profiles and events saved in GENERIC_DB_PATH (default data/system.db) for restart resilience.
  - Returns summary (best‑effort)
      - Aggregates cycles and action counts from logged run-now events, with fallback to in-memory counters.
  - React panel (scaffold)
      - Basic UI to list/create instances, start/stop, run-now, view status, returns, events, and update config.
  - Tests
      - Unit tests for the existing single-instance service and routes.
      - New tests for the manager API and returns summary.

  New files

  - services/execution/automated_trader_manager.py:1
  - server/routes/auto_trader.py:1
  - react_ui/src/components/services/AutoTraderPanel.jsx:1
  - tests/unit/test_auto_trader_manager_routes.py:1
  - tests/unit/test_auto_trader_returns_route.py:1

  Updated files

  - server/app_factory.py:148 (registered new blueprint)
  - tests/unit/test_automated_trading_service_unit.py:1 (small env fix for arbitrage test)

  Key API endpoints

  - Instances
      - GET /api/auto-trader/instances
      - POST /api/auto-trader/instances payload: {"service_id":"auto1","name":"AutoTrader #1","config":{"strategies":["balanced"],"dry_run":true,"interval_seconds":60,"max_tao_per_cycle":0.1
}}
  - Instance control
      - GET /api/auto-trader/instances/<id>/status
      - POST /api/auto-trader/instances/<id>/start
      - POST /api/auto-trader/instances/<id>/stop
      - POST /api/auto-trader/instances/<id>/run-now
  - Config + events + returns
      - GET/POST /api/auto-trader/instances/<id>/config (fields: strategies, dry_run, interval_seconds, max_tao_per_cycle)
      - GET /api/auto-trader/instances/<id>/events?limit=50
      - GET /api/auto-trader/instances/<id>/returns

  How to run tests

  - Service core + routes + manager + returns
      - source .venv/bin/activate
      - APP_ENV=testing pytest -q tests/unit/test_automated_trading_service_unit.py tests/unit/test_auto_trader_routes.py tests/unit/test_service_registry_autotrader.py tests/unit/
  test_auto_trader_manager_routes.py tests/unit/test_auto_trader_returns_route.py
  - You can also run them individually for faster feedback.

  React

  - New panel
      - react_ui/src/components/services/AutoTraderPanel.jsx:1
      - Fetches instance list, shows selected status/returns/events, and exposes create/start/stop/run-now/update-config.
  - Optional integration
      - Import and mount inside your services dashboard container where appropriate.

  Discord (what’s next)

  - Add buttons/slash commands to:
      - Toggle dry-run and set strategies from Discord.
      - Create/list/select instances (pass initial TAO allocation and strategy presets).
      - View reasoning and recent decisions via an embed with “Explain” button that opens a thread and hands off to an agent.
  - Notes
      - The service already logs results payloads that include strategy and action counts; Discord embeds can surface these fields immediately.
      - For deeper “reasoning,” capture strategy details from generate_investment_strategy into the event payload and present it on demand.

        
  Spawning additional auto-trader systems

  - Use POST /api/auto-trader/instances with your desired service_id, strategy config, dry-run setting, and per-cycle TAO cap.
  - You can create multiple instances and independently start/stop/run-now.
  - Persistence
      - Profiles are saved to DB and hydrated at manager init; instances are stopped by default after restart. You can script re-starts via your own policy or a “resume on boot” flag later.
  Visibility you asked for

  - Notifications: Events logged to DB and exposed via /events. Easy to mirror to Discord embeds.
  - Reasoning: Store strategy snapshot (already in result payload) and/or add a reason string; present via Discord and React.
  - Total number of trades + decisions: Exposed via returns summary (cycle/actions). You can expand to trade receipts later.
  - Pause + discuss: Add /instances/<id>/chat to route questions into an agent (next step). Discord can open a thread per instance.
  - Adjust strategies live: /config endpoint supports strategies, dry-run, interval, per-cycle TAO cap.
  - Persist through restarts: Profiles DB-backed; instances are hydrated at manager construction (stopped by default).
  - Endpoints: All above are available now; add chat/insights routes next.
  - Returns: Basic best-effort summary available at /returns (cycles/actions). You can iterate to realized/unrealized PnL using price snapshots and stake deltas.

  Quick cURL examples

  - Create + start a new instance
      - curl -s -X POST /api/auto-trader/instances -H 'Content-Type: application/json' -d '{"service_id":"auto1","config":{"strategies":
  ["balanced","arbitrage"],"dry_run":true,"interval_seconds":300,"max_tao_per_cycle":0.25}}'
      - curl -s -X POST /api/auto-trader/instances/auto1/start
  - One-shot cycle
      - curl -s -X POST /api/auto-trader/instances/auto1/run-now
  - Update config (flip to live trading)
      - curl -s -X POST /api/auto-trader/instances/auto1/config -H 'Content-Type: application/json' -d '{"dry_run":false,"strategies":"balanced,arbitrage"}'
  - Returns + events
      - curl -s /api/auto-trader/instances/auto1/returns
      - curl -s /api/auto-trader/instances/auto1/events?limit=50

  Next high‑impact steps (I can add on request)

  - Discord controls: add slash commands to create/list/select instances; toggle dry-run; set strategies; show reasoning; and start a discussion thread with an agent for “why” questions.
  - Returns tracking: attach per-action receipts and compute realized/unrealized PnL using snapshot prices; expose /returns?mode=realized|unrealized.
  - React polish: integrate AutoTraderPanel into ServicesDashboard; add live updates with WebSocket; add a chat/insight panel per instance.
  - Risk guardrails: enforce a per-instance allocation limit and wallet selection; add fee/slippage modeling for arbitrage rotations.

  If you want, I can wire the Discord commands next and hook the React panel into your current dashboard.





It would be nice if different instances could use the paper trading system or the real money system as well.  For example i start a real automation and a paper trading one with competing strategies so that I am able to compare 

I want to have this deeper reasoning from capturing details from generate_investment_strategy and capturing and processing the event payload using an agent to interpret and make it user friendly  

It would be helpful to havea leaderboard or way to see what automation strategies are performing the best 


Discord controls: add slash commands to create/list/select instances; toggle dry-run; set strategies; show reasoning; and start a discussion thread with an agent for “why” questions.
    -This would be helpful , these command and interacting with the discoard agent for automated trading should only workin the DM but it should give notifications to the alert channel 
Returns tracking: attach per-action receipts and compute realized/unrealized PnL using snapshot prices; expose /returns?mode=realized|unrealized.
    -This would also be a good addition 
React polish: integrate AutoTraderPanel into ServicesDashboard; add live updates with WebSocket; add a chat/insight panel per instance.
    -This is helpful but if there are issues with Websocket could we fall back to rest  
Risk guardrails: enforce a per-instance allocation limit and wallet selection; add fee/slippage modeling for arbitrage rotations.
    -Lets add these but make it optional, as long as the user is giing the amonut of TAO and it is available in their wallet then


Returns realized/unrealized: attach per-action receipts; compute PnL with snapshot prices; add /returns?mode=realized|unrealized and a richer leaderboard (PnL, Sharpe, drawdown).
Strategy insight agent: endpoint that takes the last event payload and calls your analysis agent to produce a user-friendly summary (then surface via Discord/react).
    I think it would be helpful to have a few strategies already generated based on the true data that is in the database and different trading strategies 

Discord DM threads for “why” discussions: create a thread (or just keep DM), pass context to orchestrator agent, stream back summary.
    The orchestrator should also be able to start an auto trading instance via command or it should also be able to dervice it from a users text and present a card that would dicsuss the strategie including the users free TAO and current stake listins 

Stronger persistence: record budget_spent per instance in DB and reload into service.stats.
    This is good 
Safety: opt-in guard to prevent live trades unless an admin toggles a “live_enabled” flag from Discord.
    This is a good, but i think once i set it to live during creation or via routes or what you suggest it should persist.  


I also want to make sure that if the system goes down i am automatically going to run the strategy. 

It would be helpful to see how strategies woud have performed based on the past 24 hours 

The goal is to allow the agent to trade automatically for 24 hours.
















  What’s left (I can add next)

  - Realized/unrealized PnL with receipts
      - Add receipts table (auto_trader_receipts) per add/remove with price at action time
        ME: This should be automatically shown in the Discords alert and in the React component that is  listing the trades and used to interact with the automated system
    
      - Build realized PnL by matching sells vs FIFO buys; unrealized using latest OHLC price
        ME: Please build this but also incldue a .md file explaining waht realized Pnl and etc 
        
      - /returns?mode=realized|unrealized and leaderboard fields: pnl_tao, sharpe, max drawdown
  
        -This is good but also a CSV/png export for discord would be nice
- Strategy insight agent endpoint
      - /api/auto-trader/instances/<id>/insight → send last event payload to analysis/orchestrator agent; return a friendly summary, “why” reasoning, and risks; surface via Discord/react
        Yes
  - Orchestrator‑driven creation from text
      - Add a route to accept natural language; agent proposes instance config; present card (Discord embed + React dialog) including free TAO and current stakes; user confirms to Create
      Yes a route is nice but i also want to make sure it is available in the State graph 
        ME:Perhpas we need another sub agent and to be able to pass it proper context 
  - Paper/live comparison leaderboard
      - Per instance group both modes and show side‑by‑side metrics for 24h
        ME:This should also incldue the live wallet for the user 
  - Robust Sharpe/drawdown
      - Use OHLC DB to compute daily/hourly series from allocation and derive Sharpe/drawdown properly
        ME: We should make sure proper  backfills for weeks nd longer data is avaialble especially consdiering strategy so that athe strattegy agent could consider differnt time frames for their straetgy that they generate.
  - Persist budget_spent independently of config (separate runtime table) if you prefer separation of concerns
        I think this sounds good but am not totally sure what you mean here 


  React wiring and fallback

  - The AutoTraderPanel is integrated in the dashboard and uses REST reads/writes; no WebSocket dependency. If you want live updates, I can add WS watch with REST fallback.
    ME: Lets add live updates so that we don't have to keep polling or resfresh, we can get real time  trade execution and other infromation instead of having torefresh it, it would be ncie to be able see a history here  as well as Discord 
  Quick tips

  - Keep ENABLE_AUTOMATED_TRADER_SERVICE=0 (no auto‑start) and use the manager to control instances, or enable auto‑start by setting ENABLE_AUTO_TRADER_AUTO_START=1 and per‑instance
  auto_start.
    ME: I will keep this here for now and use the manager to control istances and start them
  - For live trading safety, require live_enabled true (set via /config or /auto_create). It persists in the profile.
    ME: I should be able to enable live trading in the app during runtime, i want to leave it off by default in .env for now
  Want me to:

  - Add receipts + PnL (realized/unrealized) and expand leaderboard?
  - Add /insight endpoint that calls the analysis agent and enhance Discord with a “Why?” thread?
  - Teach the orchestrator to infer an instance from DM text and present a confirmation card (with free TAO + current stakes)?





 Fantastic — I’ve implemented the next tranche you asked for and scaffolded clean points to extend further. You now have per‑instance paper/live trading with receipts, realized/unrealized
  PnL, backtest snapshot, a DM manager, and the React panel wired into the dashboard.

  What’s new

  - Receipts + PnL (realized/unrealized)
      - DB schema
          - auto_trader_receipts: id, service_id, ts, mode, side(buy/sell), netuid, amount_tao, price_close, fee_bps, slippage_bps, strategy.
      - Auto-logging
          - On every cycle, the manager records buy/sell receipts using latest OHLC close. Works for dry, live, and paper.
      - PnL
          - Realized (FIFO): matches sells against earliest buys; sums qty*(sell_price_adj - buy_price_adj).
          - Unrealized: marks remaining lots at latest close; sums qty*(latest_close - buy_price_adj).
      - Endpoints
          - GET /api/auto-trader/instances/<id>/receipts?limit=100
          - GET /api/auto-trader/instances/<id>/returns-detailed?mode=realized|unrealized
          - GET /api/auto-trader/instances/<id>/returns        (basic counters remain)
          - GET /api/auto-trader/instances/<id>/returns/export?format=csv&mode=realized|unrealized
      - Docs
          - docs/PNL_EXPLANATION.md explains realized vs unrealized PnL, fees/slippage, and API.
  - Strategy insight endpoint
      - GET /api/auto-trader/instances/<id>/insight
          - Tries analysis_agent via tools_orchestrator.execute_agent_command(“summarize_payload”); falls back to a local summarizer pulling “reasoning” from the last cycle payload.
      - Ready to surface in Discord and React (wires are trivial to add to the DM commands and panel).
        ME: I am ready to do this and test it and full implement it i want to add to DM cmmands and panel  

- Strategy presets from live data
      - GET /api/auto-trader/strategies/presets
          - Generates balanced/momentum/contrarian via generate_investment_strategy using DB context (no mocks), returns allocation + sample reasoning.
  - Paper/live comparison hooks
      - The manager and receipts record mode; extend leaderboard to split by mode easily. Leaderboard endpoint remains /api/auto-trader/leaderboard (sorted now by cycles/adds; I’ll add PnL,
  Sharpe, drawdown in the next pass).
  - Backtest snapshot (24h) 
        ME: 24h is default but that is because i want this agent to run for 24 hour cycles it would also b enice to be able to configure logner running cycles. 
      - GET /api/auto-trader/instances/<id>/backtest?timeframe=24h
          - Approximates portfolio return using quick_returns_summary + current allocation.
  - Stronger persistence
      - budget_spent is now persisted along with config; we reload it at hydrate time and update it after each cycle.
  - React panel integrated
      - AutoTraderPanel appears in ServicesDashboard with REST-only reads/writes. Shows instances, status, events; returns and receipts endpoints are available to wire into the panel (quick
  follow-up).
  - Discord DM manager (DM-only) with alerts
      - Create/list/select; start/stop/run; config updates (strategies, dry_run, execution_mode, budget, wallet/paper user); reasoning; notifications via alerts router to your alert channel.
      - Files: services/discord/discord_auto_trader_manager_commands.py; wired in discord_bot_service_enhanced.

  Exports and alerts

  - CSV exports
      - GET /api/auto-trader/instances/<id>/returns/export?format=csv&mode=realized|unrealized
  - PNG export (queued)
      - I’ll add a simple matplotlib bar chart PNG per netuid PnL (Discord-friendly) in the next pass.
  - Discord auto-alerts
      - The DM commands already notify (start/stop/run). For per-trade receipts, I’ll hook an alert emit right after receipts insertion (next patch).

  Admin safety and persistence

  - live_enabled (defaults false) must be true to run live; set via /config or /auto_create and it persists.
  - ENABLE_AUTO_TRADER_AUTO_START off by default; keep using the manager to start instances. You can enable opt-in auto-start via ENABLE_AUTO_TRADER_AUTO_START=1 and config flag auto_start
  per instance.

  Tests added (all passing)

  - tests/unit/test_auto_trader_manager_routes.py
  - tests/unit/test_auto_trader_returns_route.py
  - tests/unit/test_auto_trader_leaderboard_and_backtest.py
  - tests/unit/test_auto_trader_receipts_and_insight.py
  - Existing service and route tests for single-instance continue to pass.

  How to try quickly

  - Create instances (live vs. paper)
      - POST /api/auto-trader/instances with config: strategies, dry_run, execution_mode (dry|live|paper), wallet_name/paper_user_id, max_tao_per_cycle, budget_tao, fee_bps, slippage_bps,
  live_enabled, auto_duration_hours.
  - Run/inspect
      - POST /api/auto-trader/instances/<id>/run-now
      - GET /api/auto-trader/instances/<id>/receipts
      - GET /api/auto-trader/instances/<id>/returns-detailed?mode=realized
      - GET /api/auto-trader/instances/<id>/returns/export?format=csv&mode=unrealized
      - GET /api/auto-trader/instances/<id>/insight
      - GET /api/auto-trader/strategies/presets

  Clarifications

  - “Persist budget_spent independently”: Right now budget_spent is stored with the profile config blob (so it persists). If you want stricter separation, I can add a small “runtime” table
  (auto_trader_runtime) with budget_spent, last_cycle, etc., and keep user config (strategy/interval/mode) separate.
    ME: THis sounds like a good idea 


  What I recommend next (can implement now if you’d like)

  - PnL → Leaderboard: Add PnL (TAO), Sharpe, and max drawdown using OHLC series and allocation weights; add a CSV/PNG export with netuid breakdowns and 24h cumulative curves. Also split
    ME: Great next step implement this please and test as you go 
  across live vs. paper on leaderboard and show live wallet details.
  - Discord per-trade alerts: Emit a brief receipt summary (netuid, amount, price, mode) to the alerts channel after each cycle; optionally attach CSV/PNG.
    ME:This is almost necessary, we should give the user the ability to get CSV/PNG if they want in the alert 
  - Insight agent: Extend /insight to always call analysis_agent with a richer prompt. In DM, add a “Why?” button to open or continue a DM thread and stream the agent’s reasoning.
     
- Orchestrator-driven creation from text: Add a route (and DM command) that accepts NL text; orchestrator proposes config (infers free TAO + stake list), shows a confirmation card (Discord
    ME this si greate and sort of the end goal i am envisioning for most of the workflows
  + React), then creates/starts the instance.
  - Live updates (WS + REST fallback): Emit Socket.IO events on receipts/events and returns snapshots; React subscribes to /topic/auto-trader/<id> and falls back to polling if WS not
  available.
    ME: This would be great 
  - Backfill hardening: Ensure OHLC backfill for 1d/7d/30d on demand so Sharpe/drawdown and strategy agents can reason across multiple horizons.
    ME:Pleaes do this a
  If you want me to proceed, I’ll:

  - Add PnL metrics to leaderboard + PNG export + Discord per-trade alerts.
  - Add the /insight agent call fully and wire into DM and panel.
  - Add a “natural language to instance” route + DM command + card.
  - Add WS events for live updates and hook panel listeners.



(A) Leaderboard Sharpe/DD polish + automatic backfills + PNG charts
    -Great idea 
(B) Discord per-trade alerts with CSV/PNG attachments and interactive “Why?” thread
    -Greate idea as well, should also be avaialble in React so i can see more why
(C) Orchestrator-driven creation from text with an interactive DM confirmation and React modal
    -Both grat ideas 
(D) React panel controls for live_enabled and auto_duration_hours, plus performance chart and downloads
    -Yes 












In this project I have a a Bittensor quant trading system.

There are some many pieces I want to focus on functionality, logging and modulaarity of my project. 

    Agents - These are agents that ahve access to different tools via the tools folder. Agents serve as interaction points between Discord and React front end and backend. 
        -Orchestrator agent is supposed to be one agent that handles giving taks to other agents so that they can achieve the requests of the users         -Subagents - perform invidualized tasks that will take on tasks from the orchestrator and perform the tasks. It would be nice if these could be called asynchhronosly and given tasks to work on by the orchestrator with and expect output to return to the orchestrator. Then orchestrator would have better management of the sub agents.
            -Alert Agent: Should be able to create modify delete and send alerts using alert service and tools. Useful as a follow up to orchestrator/subagent actions that might be something a user would want consistent notificaitons for 
            -Analysis Agents : should be able to perform complex mathematical and statistical analyssis to aid in decision making, strategy, automated trading, rebalancing, returns calculations 
            -Backtest agents: This agent hasn't been tested as much but the idea is that this agent should be able to backtest different strategies and positions against true OHLC data for the subnets 
            -data agent : should be able to get TAO And subnet information and upsert into database, combine data if requested, create new tables/scema, create CSV, reliably retrieve data from Taostats to be saved to the database 
            -database_agent: this agent should have ability to query, describe,manage database interactions that aren't handled by the data agents 
            -descision agent: This agent should help users and systems (orchestrator other agents) make decisions about different positions and strategies 
            -Knowledge agent: This agent has not been tested as much, it has tools to get knowedge from different external sources such as pdf and textbooks for strategy creation 
            -Liquidiy Agent: This agent should help answer questions and considerations regarding liquidity 
            -NCP Ollama agents: This agent just haas access to different MCP tools , shouldn't be used much , more of a catch call in incase there are tools that i have not included in the project. I don't know that his needs to be in the project it has access to the same MCP tools that you have 
            -paper_trading_agent: agent should be able to interact and expose paper trading tools and logic for easy interaction        -portfolio insights agents: should be able to give porfolio insights but also be able to context to decision, strategy, other agents to discuss how the portfolio currenlty looks 
            -rebalance agent: should be able to help users to rebalance their portfolio, 
            -risk agent: calculates the risk associated with differents stratgies and positions 
            -stake_agent: performs BTCLI commands for staking and unstaking TAO 
            -subnet_data_Agent: used to get subnet data maybe duplicate functionality with data_agent 
            -taostats agents : this agent should be able to call TAOSTATS APIs to get fresh data if needed 
            -trading_advisior: should be able to give trading advice  

        -Many of the agents themselves could probalby use better state graphs and context to revise how they operate 



        -Perhaps we need a better system in addition to the state graph that will emit and consum messages specifically for the agents. 

        -We could use more standardized communication to and from the agents, creating and interface that will allow agents to easily communicate between one another 

    Tools 
        -Tools are accessible via agents, services, backend API routes (rest, websocket)
        -Standardizing the way tools behave might give better results across all agents so tat we can have consistent logging as well a formal meanas of communication between the agents or with an event system 
        -Users should have access to these tools via chat with an agent via discord/react UI or discord comommands 
        -Tools should be checked for robustness

    Services 
    
    -Alerts : system to get trading alerts, priamrly through discord currently 
        -Could use an easier way to configure alerts, please review react components regarding the alerts
        -Perhaps there are more alerts we could add via use of different agents and tools 
        

    -Discord: contains 1 channel for  alerts, 1 channel for paper traading and also DM specific capabilities and commands that allow for the use of tools/agents 
        -Please review admin commands for robunestness and make sure they are used correctly
        -Should be able to easily start and stop the auto trader 
        -Please review all other commands 
        -Hints for filling out commands should include examples based on the tool they are calling 

    -Execution: Contains services that should be able to execute without interaction once set or happen via command 
        -Autoamted trader - this should be an automatted system that comes up with a strategy for trading positions based on historic ohlc subnetdata 
        -Rebalance - should be able to rebalance a portfolio also automatically but includes creating a strategy  

    -Monitoring
        -Anomaly detector services- detects anomalies, i would like for this to be more configurable and adjustable both within discord and the React. perhaps the setting should be stored in the database or .env file 
        -minute spike services - also increase configurability and adjustbility 
        -Samme for other services 

    -Notify 
        -Services for notifications, I believe discord notifications rely on this currently 
        -No need to work on slack/email until we are ready to integrate those 
    -Paper Trading 
        -This system should be fleshed out more, it is the most recently added but i think it bring the most value in that users and automated agents should be able to use the paper trading system to simulate strategies bac test strategies and make suggestions. 
            -The discord channel should allow users to paper trade within the channel and should give notifications of each users paper trades, returns, scoring leaderboard etc. 
            -This should be more though out oon the front end as well so that users can paper trade in real time and see how they compare against other users. This system currently works but I want you to make it more robust and add any suggestions you see to make it more intuitive to real trading with strategies 
    -Testing 
        -Backtest scheduler services , not sure this works as needed or is as fleshed out as possible, the idea is to offer a services that allows for the backtesting of different strategies against true historic data 
    

    Server-
        Bootstrap- contains code that starts backend services, I would like to have more services started by default. The either aren't being started on start up or the visibility of the servicves being live is not available or working properly in the front end.

        Routes- contain backend routes 
            -Admin logging shoudld be able to enable disable enhanced or simplified logging     
            -Alerts , should be able to create ,read , update delete alerts via backend routes 
            -Autotrader- routes to manage the auto trading, please review these thoroughly 
            



    Test folder has become so large it's hard to tell if all of the tests are still targeting what our goals are here





