from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase


def _messages_for_case(evaluation_case: EvaluationCase) -> list[dict[str, str]]:
    if evaluation_case.messages:
        return [
            {"role": message.role, "content": message.content}
            for message in evaluation_case.messages
        ]
    return [{"role": "user", "content": _input_for_case(evaluation_case)}]


def _input_for_case(evaluation_case: EvaluationCase) -> str:
    if evaluation_case.input is not None:
        return evaluation_case.input
    return evaluation_case.messages[-1].content
