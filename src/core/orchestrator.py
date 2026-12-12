from src.agents.workflow import STAGES


def prepare_relay(request, generate, progress, completed=None):
    if completed is None:
        completed = {}
    context = request.model_dump(mode="json", exclude={"owner", "delegate"})
    # Replace the two names when they also appear literally in the description.
    for name, role in ((request.owner, "Titular"), (request.delegate, "Relevo")):
        if len(name) > 2:
            context["description"] = context["description"].replace(name, role)

    for index, (agent, schema, instructions) in enumerate(STAGES, start=1):
        if agent not in completed:
            progress(index, agent, False)
            completed[agent] = generate(instructions, context, schema, agent=agent)
        result = completed[agent]
        context[agent] = result.model_dump(mode="json")
        progress(index, agent, True)
    return result
