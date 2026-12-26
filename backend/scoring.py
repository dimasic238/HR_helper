"""Правила проверки тестов без зависимости от Flask."""


def valid_test(data):
    questions = data.get("questions")
    name = data.get("test_name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 255:
        return False
    if not isinstance(questions, list) or not 1 <= len(questions) <= 50:
        return False
    for q in questions:
        if (
            not isinstance(q, dict)
            or not isinstance(q.get("text"), str)
            or not q["text"].strip()
        ):
            return False
        if type(q.get("points", 1)) is not int or not 1 <= q.get("points", 1) <= 1000:
            return False
        if q.get("type") == "text":
            continue
        if q.get("type") not in ("single", "multiple"):
            return False
        opts, keys = q.get("options"), q.get("correct_answer")
        if not all(
            isinstance(a, list)
            and a
            and all(isinstance(x, str) and x.strip() for x in a)
            for a in (opts, keys)
        ):
            return False
        if (
            len(set(opts)) < 2
            or not set(keys) <= set(opts)
            or (q["type"] == "single" and len(keys) != 1)
        ):
            return False
    return True


def grade(questions, answers):
    if not isinstance(answers, dict):
        raise ValueError("Ожидался набор ответов")
    details = []
    for q in questions:
        value = answers.get(str(q.id))
        if q.question_type == "text":
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Заполните текстовый ответ")
            correct = False  # Баллы выставляет проверяющий.
        else:
            values = [value] if q.question_type == "single" else value
            if (
                not isinstance(values, list)
                or not values
                or any(x not in (q.options or []) for x in values)
            ):
                raise ValueError("Выберите ответ из предложенных вариантов")
            correct = set(values) == set(q.correct_answer or [])
        details.append(
            dict(question_id=q.id, score=q.points if correct else 0, max_score=q.points)
        )
    return (
        sum(d["score"] for d in details),
        sum(d["max_score"] for d in details),
        details,
    )
