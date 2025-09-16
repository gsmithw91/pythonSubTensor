
# GEMINI.md: Project Overview and Development Guide

## Project Overview

This project is a **Bittensor Multi-Agent Orchestrator**, a sophisticated Python-based backend designed for quantitative trading and analysis on the Bittensor network. It features a multi-agent architecture built with **LangChain and LangGraph**, a **Flask**-based REST API and WebSocket server, and a **React** frontend for user interaction.

**Core Components:**

*   **Backend:** A Flask application that serves as the core of the system. It includes:
    *   **Multi-Agent System:** An orchestrator agent that delegates tasks to specialized agents for data collection, staking, strategy, decision-making, risk analysis, and more.
    *   **LLM Integration:** Utilizes a local **Ollama** instance with models like `llama3.1` and `gpt-oss:20b` for natural language processing and decision-making.
    *   **Bittensor Integration:** Interacts with the Bittensor network for staking and data collection, using the `bittensor` and `bittensor-cli` libraries.
    *   **REST API:** A comprehensive set of API endpoints for managing services, executing workflows, and interacting with agents.
    *   **WebSocket Server:** A Socket.IO server for real-time communication with the frontend.
*   **Frontend:** A React application that provides a user interface for interacting with the backend. It uses **Tailwind CSS** for styling, **Recharts** for charting, and communicates with the backend via HTTP and WebSockets.
*   **Discord Bot:** An optional Discord bot that provides a chat-based interface for interacting with the system, including running commands and receiving alerts.

**Key Features:**

*   **Workflow Automation:** The system provides a set of predefined workflows for common tasks, such as scraping data, reviewing portfolios, and executing investment strategies.
*   **Data Collection:** It includes tools for collecting OHLC data, subnet information, and other relevant data from the Bittensor network.
*   **Staking and Portfolio Management:** It provides tools for managing Bittensor wallets, staking, and rebalancing portfolios.
*   **Strategy and Risk Analysis:** It includes tools for developing, evaluating, and backtesting investment strategies, as well as for assessing portfolio risk.

## Building and Running

The project can be run using Docker Compose or natively.

**Docker (Recommended):**

1.  **Prerequisites:** Docker and Docker Compose must be installed.
2.  **Configuration:** Create a `.env` file based on `.env.example` and configure the necessary environment variables, such as `DISCORD_BOT_TOKEN` and wallet settings.
3.  **Start the application:**

    ```bash
    docker-compose up -d
    ```

4.  **Access the application:**
    *   **Backend API:** `http://localhost:5001`
    *   **Frontend:** `http://localhost:3000`

**Native (for development):**

1.  **Prerequisites:** Python 3.10+ and Node.js must be installed.
2.  **Backend:**

    ```bash
    # Install Python dependencies
    pip install -r requirements.txt

    # Start the backend
    ./start_backend.sh
    ```

3.  **Frontend:**

    ```bash
    # Navigate to the frontend directory
    cd react_ui

    # Install Node.js dependencies
    npm install

    # Start the frontend
    npm start
    ```

**Testing:**

*   **Backend:**

    ```bash
    # Run all tests
    pytest

    # Run a specific test file
    pytest tests/unit/test_services_routes.py
    ```

*   **Frontend:**

    ```bash
    # Run unit tests
    npm test

    # Run end-to-end tests
    npm run test:e2e
    ```

## Development Conventions

*   **Modularity:** The backend is highly modular, with a clear separation of concerns between routes, services, agents, and tools.
*   **Configuration:** The application is configured using environment variables and a `services_config.yaml` file. The `ServicesConfigLoader` class provides a unified way to access configuration from both sources.
*   **API Design:** The backend API is well-documented and follows RESTful principles. The `server/routes` directory contains all the API blueprints.
*   **Frontend Development:** The frontend is a modern React application that uses a centralized API client to interact with the backend. All API calls should be made through this client.
*   **Tool Development:** When adding new tools for the agents, it is recommended to use the `@tool` decorator from LangChain to ensure that they are correctly bound to the agents.
*   **Logging:** The application uses a centralized logging system configured in `config/logging_config.py`. Use the `get_logger` function to get a logger instance for your module.
*   **Error Handling:** The API endpoints should return consistent error responses with a `success` flag and an `error` message.
