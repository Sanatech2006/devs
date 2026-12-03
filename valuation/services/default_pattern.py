from decimal import Decimal

from valuation.models import Question


def get_default_question_specs():
    """
    Return the institutional default 28-question pattern (75 marks total):
    - Q1-Q15:  LOT, 1 mark each  (15 marks)
    - Q16-Q20: LOT, 2 marks each (10 marks)
    - Q21-Q25: MOT, 4 marks each (20 marks)
    - Q26-Q27: MOT, 10 marks each (20 marks)
    - Q28:     HOT, 10 marks     (10 marks)
    """
    specs = []
    order = 1

    for i in range(1, 16):
        specs.append((f"Q{i}", Question.Category.LOT, Decimal("1.00"), order))
        order += 1

    for i in range(16, 21):
        specs.append((f"Q{i}", Question.Category.LOT, Decimal("2.00"), order))
        order += 1

    for i in range(21, 26):
        specs.append((f"Q{i}", Question.Category.MOT, Decimal("4.00"), order))
        order += 1

    for i in range(26, 28):
        specs.append((f"Q{i}", Question.Category.MOT, Decimal("10.00"), order))
        order += 1

    specs.append(("Q28", Question.Category.HOT, Decimal("10.00"), order))
    return specs


DEFAULT_TOTAL_MARKS = Decimal("75.00")


def apply_default_question_pattern(subject):
    """Populate the default 28-question pattern for a subject if it has no questions yet."""
    if subject.questions.exists():
        return 0

    questions = [
        Question(
            subject=subject,
            question_number=q_num,
            category=category,
            maximum_marks=max_marks,
            display_order=display_order,
            is_compulsory=True,
        )
        for q_num, category, max_marks, display_order in get_default_question_specs()
    ]
    Question.objects.bulk_create(questions)
    return len(questions)
