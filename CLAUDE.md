# Hex Takehome Assignment

## Overview

This repository implements an agent to answer data analytics questions. When provided with a datawarehouse and a set of business rules, the agent then takes in a query and must produce correct and relevant SQL.

The datawarehouse and business rules may change at runtime, so never hardcode any specifics about the data. The agent must be agnostic/generic to the data available for building, testing, and evaluation.

The repository runs on Python 3.13, using Astral software for devex:

- Use `uv` for any and all package management.
  - You should also use `uv` for running one-off commands or exploratory scripts.
- Use `ty` for type checking.
- Use `ruff` for linting.

## Instructions

- The repository is structured into the following packages:

  - `framework`: Contains the core framework for the agent.
  - `tools`: Contains the tools for the agent. The candidate will likely want to add more tools to the framework.
  - `database`: Contains functions for reading from the available database. All tools or agents that need to read data should use these APIs.
  - `evaluation`: Contains evaluation code, and evaluation data for the agent. There is a separate, held-out test set that will be used to evaluate the candidate's agent against unseen data.
  - `interactive.py`: Is a script that allows the candidate to interact with their agent in a REPL-like environment.

- The agent
- After implementing changes, commit those to the git repo
- When a complete logical change (one or more commmits) that implements a new feature or capability has been completed, APPEND the following information as a new entry in the CHANGELOG.md file:
  - Commit hash
  - Straightforward description of the change. Several sentences should usually be enough
