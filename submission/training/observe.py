"""Gather only tool-visible inputs for fitting a non-LLM on training questions."""


class Observer:
    def act(self, observation):
        history = observation["history"]
        if not history:
            return {"tool": "check", "sql": observation["issue_sql"]}
        if len(history) == 1:
            return {"tool": "repair_hint"}
        return {"tool": "submit", "sql": observation["issue_sql"]}


def create_agent(checkpoint=None):
    return Observer()
