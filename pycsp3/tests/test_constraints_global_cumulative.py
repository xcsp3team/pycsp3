"""
Tests of the constraint Cumulative of the section Constraints (Global) of the API
(https://pycsp.org/documentation/api/constraints-global/#Cumulative): the function Cumulative(), with tasks given by tuples (or Task objects) or by
the named parameters origins, lengths, ends and heights, subject to a condition, in groups of constraints, in logical expressions and as an objective.

Each constraint is solved with ACE, CHOCO and COSOCO, all the solutions being compared with the ones computed by brute force.
According to XCSP3 (Semantics 25 of XCSP3-core, Semantics 38 of XCSP3 for <ends>), with the time points of the horizon (#354):
 - cumulative(X, L, H, (op, k)) holds iff, at each time point t of the horizon lo <= t < hi, the sum of the heights h_i of the tasks such that
   x_i <= t < x_i + l_i satisfies (op, k), lo being the smallest possible origin and hi the largest possible end (the largest origin plus the largest
   length), given by the domains; the time points of the horizon where no task is in progress count too (sum 0);
 - with <ends>, we have additionally x_i + l_i = e_i for each task i;
 - with a condition other than (lt, k) and (le, k), which the solvers do not accept, the constraint is decomposed by PyCSP3 (#354).
"""

import pytest

from harness import assert_fails, assert_optimum, assert_solutions, brute_force, bug, bug_for

# Bugs of PyCSP3 (issues)
TASKS_ITERABLE = "#345: Cumulative() fails when the tasks are given by an iterable such as zip() (TypeError: 'zip' object is not subscriptable)"
RANGES = "#346: Cumulative() refuses a range given as lengths or heights (TypeError: Wrong type for [range(1, 4)])"
FEWER_THAN_TWO_TASKS = ("#347: Cumulative() with fewer than two tasks: with tasks=, the end and a length that can be 0 are lost; with origins=, a "
                        "constraint cumulative with one task or no task is written (XCSP3 requires two tasks; ACE and CHOCO fail without task)")
BOOLEANS = "#348: Cumulative() accepts Booleans as lengths and heights (True is written as is, or confused with 1)"
NEGATIVE = "#349: Cumulative() accepts negative lengths and heights (NoOverlap() refuses negative lengths since #340)"
INVALID_ARGUMENTS = "#350: Cumulative() gives an AssertionError without message or an internal TypeError for some invalid arguments"
ENDS = ("#351: Cumulative() refuses integers and expressions as ends (they are replaced by auxiliary variables for origins, lengths and heights), "
        "and reports a None in ends as a wrong number of ends")
ARITHMETIC_TERM = "#352: a component Cumulative used as an arithmetic term gives an AssertionError without message"
OBJECTIVE = "#353: minimize(Cumulative(...)) writes an objective of type cumulative, which is not part of XCSP3 (NullPointerException in ACE and CHOCO)"
EMPTY_SUPPORTS = ("(to be reported) ACE and CHOCO fail on a table with an empty set of supports, recognized as false by the parser "
                  "(buildCtrFalse(): RuntimeException: Constraint with only conflicts)")

# Bugs of the solvers (sections of the description of PR #344, to be reported in the repositories of the solvers)
ACE_NEGATIVE_ORIGINS = "PR #344, ACE1: ACE: ERROR without message (control in Cumulative) when an origin can be negative"
ACE_SHARED = ("PR #344, ACE2: ACE fails when a variable is shared by two tasks (ArrayIndexOutOfBoundsException in Cumulative.isSatisfiedBy) or is both an "
              "origin and a length (ERROR without message, control in CumulativeVarW.maxWidth)")
CHOCO_DUPLICATES = "PR #344, CHOCO1: CHOCO gives solutions several times"
CHOCO_ENDS = "PR #344, CHOCO2: CHOCO ignores <ends> (wrong solutions, the ends being free)"
COSOCO_OPERATOR = "PR #344, cosoco1: cosoco ignores the operator of the condition (lt, in and notin are handled as le)"
COSOCO_EVALUATE_SET = ("(to be reported) cosoco: c can't evaluate set (status UNKNOWN) on a disjunction containing a conjunction of six expressions "
                       "with in(v,set(...)), also without Cumulative (or(eq(z,1),and(in(v[0],set(0,1)),eq(v[1],0),...)))")
COSOCO_NEGATIVE_ORIGINS = "PR #344, cosoco2: cosoco: Solution Error (constraint Cumulative is not valid) when an origin can be negative"

# Cases that a solver says it does not handle (skipped)
ACE_ENDS = "ACE: <ends> is not implemented (unimplemented case for cumulative)"
COSOCO_ENDS = "COSOCO: <ends> is not supported (s UNSUPPORTED)"
COSOCO_REPEATED = "COSOCO: a variable cannot be repeated in the scope of cumulative (scope contains variable many times)"
COSOCO_VARIABLE_LENGTHS_AND_LIMIT = "COSOCO: variable lengths with a variable limit are not implemented (s UNSUPPORTED)"


# The failures, by test
KNOWN_BUGS = {
    "test_cumulative[CHOCO-3-lengths4-heights4-3]": CHOCO_DUPLICATES,
    "test_cumulative[CHOCO-3-lengths6-heights6-4]": CHOCO_DUPLICATES,
    "test_cumulative_as_an_arithmetic_term[added to a variable]": ARITHMETIC_TERM,
    "test_cumulative_as_an_arithmetic_term[in a sum]": ARITHMETIC_TERM,
    "test_cumulative_as_an_arithmetic_term[plus an integer]": ARITHMETIC_TERM,
    "test_cumulative_as_an_objective": OBJECTIVE,
    "test_cumulative_decomposed_in_logical_expressions[COSOCO-in]": COSOCO_EVALUATE_SET,
    "test_cumulative_decomposed_in_logical_expressions[COSOCO-not in]": COSOCO_EVALUATE_SET,
    "test_cumulative_decomposed_without_task_in_progress[ACE-never]": EMPTY_SUPPORTS,
    "test_cumulative_decomposed_without_task_in_progress[CHOCO-never]": EMPTY_SUPPORTS,
    "test_cumulative_example_minimizing_the_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_example_project_scheduling[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_example_with_ends[CHOCO]": CHOCO_ENDS,
    "test_cumulative_forms[ACE-tasks zip]": TASKS_ITERABLE,
    "test_cumulative_forms[CHOCO-tasks zip]": TASKS_ITERABLE,
    "test_cumulative_forms[COSOCO-tasks zip]": TASKS_ITERABLE,
    "test_cumulative_with_a_loose_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_a_repeated_origin[ACE]": ACE_SHARED,
    "test_cumulative_with_a_single_length_or_height[ACE-ranges]": RANGES,
    "test_cumulative_with_a_single_length_or_height[CHOCO-both integers]": CHOCO_DUPLICATES,
    "test_cumulative_with_a_single_length_or_height[CHOCO-integer height]": CHOCO_DUPLICATES,
    "test_cumulative_with_a_single_length_or_height[CHOCO-integer length]": CHOCO_DUPLICATES,
    "test_cumulative_with_a_single_length_or_height[CHOCO-ranges]": RANGES,
    "test_cumulative_with_a_single_length_or_height[COSOCO-ranges]": RANGES,
    "test_cumulative_with_a_variable_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_a_variable_limit_given_first[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_an_expression_as_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_an_origin_being_a_length[ACE]": ACE_SHARED,
    "test_cumulative_with_booleans[Boolean height]": BOOLEANS,
    "test_cumulative_with_booleans[Boolean heights]": BOOLEANS,
    "test_cumulative_with_booleans[Boolean in a task]": BOOLEANS,
    "test_cumulative_with_booleans[Boolean length]": BOOLEANS,
    "test_cumulative_with_booleans[Boolean lengths]": BOOLEANS,
    "test_cumulative_with_conditions_le_and_lt[COSOCO-gt reversed]": COSOCO_OPERATOR,
    "test_cumulative_with_conditions_le_and_lt[COSOCO-lt 2]": COSOCO_OPERATOR,
    "test_cumulative_with_conditions_le_and_lt[COSOCO-lt]": COSOCO_OPERATOR,
    "test_cumulative_with_ends[CHOCO]": CHOCO_ENDS,
    "test_cumulative_with_ends_and_variable_lengths[CHOCO]": CHOCO_ENDS,
    "test_cumulative_with_ends_being_expressions_or_integers[expression]": ENDS,
    "test_cumulative_with_ends_being_expressions_or_integers[integer]": ENDS,
    "test_cumulative_with_ends_given_by_tasks[CHOCO]": CHOCO_ENDS,
    "test_cumulative_with_expressions_as_lengths_and_heights[CHOCO-expression height]": CHOCO_DUPLICATES,
    "test_cumulative_with_invalid_arguments[None in ends]": ENDS,
    "test_cumulative_with_invalid_arguments[integer tasks]": INVALID_ARGUMENTS,
    "test_cumulative_with_invalid_arguments[origins positional]": INVALID_ARGUMENTS,
    "test_cumulative_with_invalid_arguments[tasks and heights]": INVALID_ARGUMENTS,
    "test_cumulative_with_invalid_arguments[tasks and origins]": INVALID_ARGUMENTS,
    "test_cumulative_with_negative_lengths_or_heights[negative height]": NEGATIVE,
    "test_cumulative_with_negative_lengths_or_heights[negative heights]": NEGATIVE,
    "test_cumulative_with_negative_lengths_or_heights[negative length in a task]": NEGATIVE,
    "test_cumulative_with_negative_lengths_or_heights[negative length]": NEGATIVE,
    "test_cumulative_with_negative_lengths_or_heights[negative lengths]": NEGATIVE,
    "test_cumulative_with_one_task[ACE-tasks above]": EMPTY_SUPPORTS,
    "test_cumulative_with_one_task[CHOCO-tasks above]": EMPTY_SUPPORTS,
    "test_cumulative_with_one_task_and_its_end[ACE-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_and_its_end[CHOCO-origins]": CHOCO_ENDS,
    "test_cumulative_with_one_task_and_its_end[CHOCO-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_and_its_end[COSOCO-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_whose_length_can_be_0[ACE-origins]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_whose_length_can_be_0[ACE-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_whose_length_can_be_0[CHOCO-origins]": CHOCO_DUPLICATES,
    "test_cumulative_with_one_task_whose_length_can_be_0[CHOCO-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_one_task_whose_length_can_be_0[COSOCO-tasks]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_with_variable_heights[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_variable_heights_and_a_variable_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_variable_heights_that_can_be_0[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_other_conditions[ACE-eq 0]": EMPTY_SUPPORTS,
    "test_cumulative_with_other_conditions[ACE-eq]": EMPTY_SUPPORTS,
    "test_cumulative_with_other_conditions[CHOCO-eq 0]": EMPTY_SUPPORTS,
    "test_cumulative_with_other_conditions[CHOCO-eq]": EMPTY_SUPPORTS,
    "test_cumulative_with_variable_lengths_and_a_variable_limit[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_variable_lengths_and_heights[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_variable_lengths_that_can_be_0[CHOCO]": CHOCO_DUPLICATES,
    "test_cumulative_with_variables_and_integers[CHOCO-heights]": CHOCO_DUPLICATES,
    "test_cumulative_with_various_domains[ACE-negative values]": ACE_NEGATIVE_ORIGINS,
    "test_cumulative_with_various_domains[COSOCO-negative values]": COSOCO_NEGATIVE_ORIGINS,
    "test_cumulative_with_zeros[CHOCO-all lengths 0]": CHOCO_DUPLICATES,
    "test_cumulative_with_zeros[CHOCO-length 0]": CHOCO_DUPLICATES,
    "test_cumulative_without_task[ACE-origins]": FEWER_THAN_TWO_TASKS,
    "test_cumulative_without_task[CHOCO-origins]": FEWER_THAN_TWO_TASKS,
    "test_cumulatives_in_a_group[CHOCO]": CHOCO_DUPLICATES,
    "test_xcsp3_cumulative_with_fewer_than_two_tasks[no origin]": FEWER_THAN_TWO_TASKS,
    "test_xcsp3_cumulative_with_fewer_than_two_tasks[one origin]": FEWER_THAN_TWO_TASKS,
}
SOLVER_SKIPS = {
    "test_cumulative_example_minimizing_the_limit[COSOCO]": COSOCO_VARIABLE_LENGTHS_AND_LIMIT,
    "test_cumulative_example_with_ends[ACE]": ACE_ENDS,
    "test_cumulative_example_with_ends[COSOCO]": COSOCO_ENDS,
    "test_cumulative_with_a_repeated_origin[COSOCO]": COSOCO_REPEATED,
    "test_cumulative_with_ends[ACE]": ACE_ENDS,
    "test_cumulative_with_ends[COSOCO]": COSOCO_ENDS,
    "test_cumulative_with_ends_and_variable_lengths[ACE]": ACE_ENDS,
    "test_cumulative_with_ends_and_variable_lengths[COSOCO]": COSOCO_ENDS,
    "test_cumulative_with_ends_given_by_tasks[ACE]": ACE_ENDS,
    "test_cumulative_with_ends_given_by_tasks[COSOCO]": COSOCO_ENDS,
    "test_cumulative_with_one_task_and_its_end[ACE-origins]": ACE_ENDS,
    "test_cumulative_with_one_task_and_its_end[COSOCO-origins]": COSOCO_ENDS,
    "test_cumulative_with_variable_lengths_and_a_variable_limit[COSOCO]": COSOCO_VARIABLE_LENGTHS_AND_LIMIT,
}


@pytest.fixture(autouse=True)
def _known_failures_of_the_solvers(request):
    if request.node.name in SOLVER_SKIPS:
        pytest.skip(SOLVER_SKIPS[request.node.name])
    if request.node.name in KNOWN_BUGS:
        request.applymarker(bug(KNOWN_BUGS[request.node.name]))


OPERATORS = {"le": lambda a, b: a <= b, "lt": lambda a, b: a < b, "ge": lambda a, b: a >= b, "gt": lambda a, b: a > b,
             "eq": lambda a, b: a == b, "ne": lambda a, b: a != b}


def cumulative(x, lengths, heights, limit, op="le", ends=None, horizon=None):
    """Returns True if the tasks of origins x, lengths and heights satisfy the condition (op, limit) at each time point lo <= t < hi of the
    horizon (lo, hi) (Semantics 25, #354), the time points where no task is in progress (cumulated height 0) counting too; op can also be a
    predicate on the cumulated height. Without horizon (only for le and lt, with limits that are not negative and heights that are not negative,
    so that the time points where no task is in progress do not matter), the time points are those where a task is in progress."""
    if ends is not None and any(x[i] + lengths[i] != ends[i] for i in range(len(x))):
        return False
    assert horizon is not None or op in ("le", "lt")
    check = op if callable(op) else (lambda s: OPERATORS[op](s, limit))
    times = range(*horizon) if horizon is not None else {t for i in range(len(x)) for t in range(x[i], x[i] + lengths[i])}
    return all(check(sum(heights[i] for i in range(len(x)) if x[i] <= t < x[i] + lengths[i])) for t in times)


def horizon(origins, lengths):
    """Returns the horizon (lo, hi) for the specified domains of origins and lengths (integers for fixed lengths): lo is the smallest possible origin
    and hi the largest possible end (#354)."""
    return min(min(d) for d in origins), max(max(d) + (lg if isinstance(lg, int) else max(lg)) for d, lg in zip(origins, lengths))


def check(run, solver, code, domains, predicate, args=()):
    r = run(code, solver=solver, args=args)
    assert_solutions(r, brute_force(domains, predicate))
    return r


def arrays(*specs):
    """Returns the code declaring the specified arrays, given as (name, size, dom)."""
    return "".join(f"{name} = VarArray(size={n}, dom={dom})\n" for name, n, dom in specs)


X3 = arrays(("x", 3, "range(4)"))
D3 = [range(4)] * 3
L, H = [1, 2, 2], [1, 2, 1]
C = "Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1])"
HZ3 = horizon(D3, L)  # (0, 5)


def _text(e):
    return " ".join(e.text.split()) if e is not None and e.text else None


# ------------------------------------------------------------------------------------------------------- solutions

@pytest.mark.parametrize("n, lengths, heights, limit", [
    (2, [1, 2], [1, 1], 1), (2, [2, 2], [2, 1], 2), (3, [1, 2, 2], [1, 2, 1], 2), (3, [2, 2, 2], [1, 1, 1], 2), (3, [1, 1, 1], [2, 2, 2], 3),
    (4, [1, 2, 1, 2], [1, 1, 2, 1], 2), (3, [1, 2, 2], [1, 2, 1], 4),
])
def test_cumulative(run, solver, n, lengths, heights, limit):
    code = arrays(("x", n, "range(4)")) + f"satisfy(Cumulative(origins=x, lengths={lengths}, heights={heights}) <= {limit})"
    check(run, solver, code, [range(4)] * n, lambda *t: cumulative(t, lengths, heights, limit))


@pytest.mark.parametrize("arguments", [
    "origins=x, lengths=[1, 2, 2], heights=[1, 2, 1]",
    "origins=x[:], lengths=(1, 2, 2), heights=(1, 2, 1)",
    "origins=tuple(x), lengths=[1, 2, 2], heights=[1, 2, 1]",
    "origins=(v for v in x), lengths=[1, 2, 2], heights=[1, 2, 1]",
    "heights=[1, 2, 1], lengths=[1, 2, 2], origins=x",
    "tasks=[(x[0], 1, 1), (x[1], 2, 2), (x[2], 2, 1)]",
    "[(x[0], 1, 1), (x[1], 2, 2), (x[2], 2, 1)]",
    "[[x[0], 1, 1], [x[1], 2, 2], [x[2], 2, 1]]",
    "tasks=((x[i], [1, 2, 2][i], [1, 2, 1][i]) for i in range(3))",
    "tasks=zip(x, [1, 2, 2], [1, 2, 1])",
    "[Task(origin=x[i], length=[1, 2, 2][i], height=[1, 2, 1][i]) for i in range(3)]",
    "[Task(x[i], [1, 2, 2][i], [1, 2, 1][i]) for i in range(3)]",
], ids=["lists", "tuples", "tuple of origins", "generator", "parameters swapped", "tasks", "tasks positional", "tasks as lists", "tasks generator",
        "tasks zip", "Task objects", "Task positional"])
def test_cumulative_forms(run, solver, arguments):
    check(run, solver, X3 + f"satisfy(Cumulative({arguments}) <= 2)", D3, lambda *t: cumulative(t, L, H, 2))


@pytest.mark.parametrize("arguments, lengths, heights", [
    ("lengths=2, heights=1", [2, 2, 2], [1, 1, 1]),
    ("lengths=[1, 2, 2], heights=1", [1, 2, 2], [1, 1, 1]),
    ("lengths=2, heights=[1, 2, 1]", [2, 2, 2], [1, 2, 1]),
    ("lengths=range(1, 4), heights=range(1, 4)", [1, 2, 3], [1, 2, 3]),
], ids=["both integers", "integer height", "integer length", "ranges"])
def test_cumulative_with_a_single_length_or_height(run, solver, arguments, lengths, heights):
    # an integer given as lengths (or heights) is the length (or height) of each task
    check(run, solver, X3 + f"satisfy(Cumulative(origins=x, {arguments}) <= 3)", D3, lambda *t: cumulative(t, lengths, heights, 3))


def test_cumulative_with_origins_in_another_order(run, solver):
    check(run, solver, X3 + "satisfy(Cumulative(origins=[x[2], x[0], x[1]], lengths=[1, 2, 2], heights=[1, 2, 1]) <= 2)", D3,
          lambda a, b, c: cumulative((c, a, b), L, H, 2))


@pytest.mark.parametrize("dom, values", [("range(-2, 2)", range(-2, 2)), ("{0, 2, 3, 5}", [0, 2, 3, 5]), ("range(3, 7)", range(3, 7))],
                         ids=["negative values", "holes", "shifted"])
def test_cumulative_with_various_domains(run, solver, dom, values):
    check(run, solver, arrays(("x", 3, dom)) + f"satisfy({C} <= 2)", [values] * 3, lambda *t: cumulative(t, L, H, 2))


@pytest.mark.parametrize("heights, limit", [([3, 1, 1], 2), ([1, 2, 1], 0), ([1, 2, 1], -1)], ids=["a height above the limit", "limit 0", "limit -1"])
def test_cumulative_without_solution(run, solver, heights, limit):
    check(run, solver, X3 + f"satisfy(Cumulative(origins=x, lengths=[1, 2, 2], heights={heights}) <= {limit})", D3,
          lambda *t: cumulative(t, L, heights, limit))


def test_cumulative_too_many_tasks_for_the_horizon(run, solver):
    # four tasks of length 2 and height 2, with a limit 2 and origins in 0..2: at most two tasks can be placed
    check(run, solver, arrays(("x", 3, "range(3)")) + "satisfy(Cumulative(origins=x, lengths=2, heights=2) <= 2)", [range(3)] * 3,
          lambda *t: cumulative(t, [2] * 3, [2] * 3, 2))


def test_cumulative_with_a_loose_limit(run, solver):
    # the limit is never reached: every assignment is a solution
    check(run, solver, X3 + f"satisfy({C} <= 4)", D3, lambda *t: True)


# ------------------------------------------------------------------------------------------------------- conditions

@pytest.mark.parametrize("condition, op, limit", [
    ("<= 2", "le", 2), ("< 3", "lt", 3), ("< 2", "lt", 2), ("2 >= {c}", "le", 2), ("3 > {c}", "lt", 3),
], ids=["le", "lt", "lt 2", "ge reversed", "gt reversed"])
def test_cumulative_with_conditions_le_and_lt(run, solver, condition, op, limit):
    constraint = condition.format(c=C) if "{c}" in condition else C + " " + condition
    check(run, solver, X3 + f"satisfy({constraint})", D3, lambda *t: cumulative(t, L, H, limit, op))


@pytest.mark.parametrize("condition, op, limit", [
    (">= 1", "ge", 1), ("> 0", "gt", 0), ("== 1", "eq", 1), ("== 0", "eq", 0), ("!= 2", "ne", 2), ("!= 3", "ne", 3),
], ids=["ge", "gt", "eq", "eq 0", "ne", "ne 3"])
def test_cumulative_with_other_conditions(run, solver, condition, op, limit):
    # decomposed (#354): the condition holds at each time point 0 <= t < 5 of the horizon, the time points where no task is in progress counting (sum 0)
    check(run, solver, X3 + f"satisfy({C} {condition})", D3, lambda *t: cumulative(t, L, H, limit, op, horizon=HZ3))


@pytest.mark.parametrize("condition, predicate", [
    ("in range(3)", lambda s: 0 <= s <= 2),
    ("in {0, 1, 2}", lambda s: s in (0, 1, 2)),
    ("in range(1, 3)", lambda s: 1 <= s <= 2),
    ("not in {2, 3}", lambda s: s not in (2, 3)),
    ("not in range(3, 10)", lambda s: s < 3),
], ids=["in range", "in set", "in range without 0", "not in set", "not in range"])
def test_cumulative_with_conditions_in_and_not_in(run, solver, condition, predicate):
    check(run, solver, X3 + f"satisfy({C} {condition})", D3, lambda *t: cumulative(t, L, H, None, predicate, horizon=HZ3))


def test_cumulative_with_a_variable_limit(run, solver):
    check(run, solver, X3 + f"z = Var(dom=range(4))\nsatisfy({C} <= z)", D3 + [range(4)], lambda a, b, c, z: cumulative((a, b, c), L, H, z))


def test_cumulative_with_an_expression_as_limit(run, solver):
    check(run, solver, X3 + f"z = Var(dom=range(3))\nsatisfy({C} <= z + 1)", D3 + [range(3)],
          lambda a, b, c, z: cumulative((a, b, c), L, H, z + 1))


def test_cumulative_with_a_variable_limit_given_first(run, solver):
    check(run, solver, X3 + f"z = Var(dom=range(4))\nsatisfy(z >= {C})", D3 + [range(4)], lambda a, b, c, z: cumulative((a, b, c), L, H, z))


def test_cumulative_with_the_condition_parameter(run, solver):
    check(run, solver, X3 + "satisfy(Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=('le', 2)))", D3,
          lambda *t: cumulative(t, L, H, 2))


# ------------------------------------------------------------------------------------------------------- decomposition (#354)

@pytest.mark.parametrize("dom, domain, condition, predicate", [
    ("range(2, 5)", range(2, 5), ">= 1", lambda s: s >= 1),
    ("range(-2, 2)", range(-2, 2), "!= 2", lambda s: s != 2),
    ("{0, 3}", (0, 3), "in {0, 1, 3}", lambda s: s in (0, 1, 3)),
    ("{1, 2, 4}", (1, 2, 4), "in range(1, 4)", lambda s: 1 <= s <= 3),
], ids=["shifted", "negative", "gap", "gaps"])
def test_cumulative_decomposed_with_various_domains(run, solver, dom, domain, condition, predicate):
    # the horizon is given by the domains: from the smallest possible origin to the largest possible end (excluded)
    hz = horizon([domain] * 3, L)
    check(run, solver, arrays(("x", 3, dom)) + f"satisfy({C} {condition})", [domain] * 3, lambda *t: cumulative(t, L, H, None, predicate, horizon=hz))


@pytest.mark.parametrize("constraint, op", [(C + " >= z", "ge"), (C + " > z", "gt"), (C + " == z", "eq"), (C + " != z", "ne"), ("z <= " + C, "ge")],
                         ids=["ge", "gt", "eq", "ne", "reversed"])
def test_cumulative_decomposed_with_a_variable_limit(run, solver, constraint, op):
    check(run, solver, X3 + f"z = Var(dom=range(3))\nsatisfy({constraint})", D3 + [range(3)],
          lambda a, b, c, z: cumulative((a, b, c), L, H, z, op, horizon=HZ3))


def test_cumulative_decomposed_with_an_expression_as_limit(run, solver):
    check(run, solver, X3 + f"z = Var(dom=range(3))\nsatisfy({C} != z + 1)", D3 + [range(3)],
          lambda a, b, c, z: cumulative((a, b, c), L, H, z + 1, "ne", horizon=HZ3))


def test_cumulative_decomposed_with_variable_lengths_that_can_be_0(run, solver):
    code = arrays(("x", 2, "range(3)"), ("l", 2, "range(3)")) + "satisfy(Cumulative(origins=x, lengths=l, heights=[2, 1]) != 1)"
    hz = horizon([range(3)] * 2, [range(3)] * 2)
    check(run, solver, code, [range(3)] * 4, lambda x0, x1, l0, l1: cumulative((x0, x1), (l0, l1), (2, 1), 1, "ne", horizon=hz))


def test_cumulative_decomposed_with_variable_heights_that_can_be_0(run, solver):
    code = arrays(("x", 2, "range(3)"), ("h", 2, "range(3)")) + "satisfy(Cumulative(origins=x, lengths=[2, 2], heights=h) in {0, 2})"
    hz = horizon([range(3)] * 2, [2, 2])
    check(run, solver, code, [range(3)] * 4, lambda x0, x1, h0, h1: cumulative((x0, x1), (2, 2), (h0, h1), None, lambda s: s in (0, 2), horizon=hz))


def test_cumulative_decomposed_with_variable_lengths_heights_and_limit(run, solver):
    code = arrays(("x", 2, "range(3)"), ("l", 2, "range(1, 3)"), ("h", 2, "range(3)")) + "z = Var(dom=range(3))\n" + \
           "satisfy(Cumulative(origins=x, lengths=l, heights=h) >= z)"
    hz = horizon([range(3)] * 2, [range(1, 3)] * 2)
    check(run, solver, code, [range(3)] * 2 + [range(1, 3)] * 2 + [range(3)] * 3,
          lambda x0, x1, l0, l1, h0, h1, z: cumulative((x0, x1), (l0, l1), (h0, h1), z, "ge", horizon=hz))


@pytest.mark.parametrize("lengths, heights, condition, op, limit", [
    ("[1, 0, 2]", "[1, 5, 1]", "!= 0", "ne", 0), ("[2, 2, 2]", "[1, 0, 2]", ">= 1", "ge", 1), ("[2, 0, 2]", "[1, 2, 0]", "== 1", "eq", 1),
], ids=["length 0", "height 0", "both"])
def test_cumulative_decomposed_with_zeros(run, solver, lengths, heights, condition, op, limit):
    # a task of length 0 is never in progress, and a task of height 0 consumes nothing; they count for the horizon
    ls, hs = eval(lengths), eval(heights)
    hz = horizon(D3, ls)
    check(run, solver, X3 + f"satisfy(Cumulative(origins=x, lengths={lengths}, heights={heights}) {condition})", D3,
          lambda *t: cumulative(t, ls, hs, limit, op, horizon=hz))


@pytest.mark.parametrize("condition, predicate", [(">= 1", lambda a, b, c: False), ("== 0", lambda a, b, c: a < b)], ids=["never", "always"])
def test_cumulative_decomposed_without_task_in_progress(run, solver, condition, predicate):
    # with lengths 0, the cumulated height is 0 at each time point of the horizon: the condition is known when compiling
    check(run, solver, X3 + f"satisfy(x[0] < x[1], Cumulative(origins=x, lengths=[0, 0, 0], heights=[1, 2, 1]) {condition})", D3, predicate)


@pytest.mark.parametrize("constraint", ["Cumulative(origins=x, lengths=[1, 2], ends=e, heights=[1, 2]) {}",
                                        "Cumulative(tasks=[(x[0], 1, e[0], 1), (x[1], 2, e[1], 2)]) {}"], ids=["origins", "tasks"])
@pytest.mark.parametrize("condition, op, limit", [(">= 1", "ge", 1), ("!= 1", "ne", 1)], ids=["ge", "ne"])
def test_cumulative_decomposed_with_ends(run, solver, constraint, condition, op, limit):
    # the ends are given by x[i] + l[i] == e[i] (the solvers do not need to handle <ends>)
    code = arrays(("x", 2, "range(2)"), ("e", 2, "range(5)")) + f"satisfy({constraint.format(condition)})"
    hz = horizon([range(2)] * 2, [1, 2])
    check(run, solver, code, [range(2)] * 2 + [range(5)] * 2,
          lambda x0, x1, e0, e1: cumulative((x0, x1), (1, 2), (1, 2), limit, op, ends=(e0, e1), horizon=hz))


@pytest.mark.parametrize("constraint, predicate", [
    ("Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=('ge', 1))", lambda s: s >= 1),
    ("Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=('in', range(1, 4)))", lambda s: 1 <= s <= 3),
    (C + ".is_in({0, 1, 3})", lambda s: s in (0, 1, 3)),
    (C + ".not_among(range(2, 4))", lambda s: s not in (2, 3)),
], ids=["condition ge", "condition in", "is_in", "not_among"])
def test_cumulative_decomposed_given_otherwise(run, solver, constraint, predicate):
    check(run, solver, X3 + f"satisfy({constraint})", D3, lambda *t: cumulative(t, L, H, None, predicate, horizon=HZ3))


def test_cumulatives_decomposed_in_a_list(run, solver):
    check(run, solver, X3 + f"satisfy([{C} != i for i in (1, 3)])", D3, lambda *t: cumulative(t, L, H, None, lambda s: s not in (1, 3), horizon=HZ3))


@pytest.mark.parametrize("constraint, predicate", [
    ("~(" + C + " >= 1)", lambda t, z: not cumulative(t, L, H, 1, "ge", horizon=HZ3)),
    ("(" + C + " >= 1) | (z == 1)", lambda t, z: cumulative(t, L, H, 1, "ge", horizon=HZ3) or z == 1),
    ("(z == 1) | (" + C + " >= 1)", lambda t, z: cumulative(t, L, H, 1, "ge", horizon=HZ3) or z == 1),
    ("(z == 1) & (" + C + " != 2)", lambda t, z: cumulative(t, L, H, 2, "ne", horizon=HZ3) and z == 1),
    ("(" + C + " >= 1) ^ (z == 1)", lambda t, z: cumulative(t, L, H, 1, "ge", horizon=HZ3) != (z == 1)),
    ("imply(z == 1, " + C + " >= 1)", lambda t, z: z != 1 or cumulative(t, L, H, 1, "ge", horizon=HZ3)),
    ("(" + C + " in {1, 2}) | (z == 1)", lambda t, z: cumulative(t, L, H, None, lambda s: s in (1, 2), horizon=HZ3) or z == 1),
    ("(" + C + " not in {1, 2}) | (z == 1)", lambda t, z: cumulative(t, L, H, None, lambda s: s not in (1, 2), horizon=HZ3) or z == 1),
], ids=["not", "or", "or reversed", "and", "xor", "imply", "in", "not in"])
def test_cumulative_decomposed_in_logical_expressions(run, solver, constraint, predicate):
    # the decomposition is the conjunction of its constraints, the auxiliary variables being posted outside the expression
    check(run, solver, X3 + f"z = Var(dom=range(3))\nsatisfy({constraint})", D3 + [range(3)], lambda a, b, c, z: predicate((a, b, c), z))


# ------------------------------------------------------------------------------------------------------- variable lengths and heights

def test_cumulative_with_variable_lengths(run, solver):
    code = arrays(("x", 2, "range(4)"), ("l", 2, "range(1, 3)")) + "satisfy(Cumulative(origins=x, lengths=l, heights=[2, 1]) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(1, 3)] * 2, lambda x0, x1, l0, l1: cumulative((x0, x1), (l0, l1), (2, 1), 2))


def test_cumulative_with_variable_heights(run, solver):
    code = arrays(("x", 2, "range(4)"), ("h", 2, "range(1, 3)")) + "satisfy(Cumulative(origins=x, lengths=[2, 2], heights=h) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(1, 3)] * 2, lambda x0, x1, h0, h1: cumulative((x0, x1), (2, 2), (h0, h1), 2))


def test_cumulative_with_variable_lengths_and_heights(run, solver):
    code = arrays(("x", 2, "range(3)"), ("l", 2, "range(1, 3)"), ("h", 2, "range(1, 3)")) + "satisfy(Cumulative(origins=x, lengths=l, heights=h) <= 2)"
    check(run, solver, code, [range(3)] * 2 + [range(1, 3)] * 4,
          lambda x0, x1, l0, l1, h0, h1: cumulative((x0, x1), (l0, l1), (h0, h1), 2))


def test_cumulative_with_variable_lengths_and_a_variable_limit(run, solver):
    code = arrays(("x", 2, "range(3)"), ("l", 2, "range(1, 3)")) + "z = Var(dom=range(4))\nsatisfy(Cumulative(origins=x, lengths=l, heights=[2, 1]) <= z)"
    check(run, solver, code, [range(3)] * 2 + [range(1, 3)] * 2 + [range(4)],
          lambda x0, x1, l0, l1, z: cumulative((x0, x1), (l0, l1), (2, 1), z))


def test_cumulative_with_variable_heights_and_a_variable_limit(run, solver):
    code = arrays(("x", 2, "range(3)"), ("h", 2, "range(1, 3)")) + "z = Var(dom=range(4))\nsatisfy(Cumulative(origins=x, lengths=[2, 1], heights=h) <= z)"
    check(run, solver, code, [range(3)] * 2 + [range(1, 3)] * 2 + [range(4)],
          lambda x0, x1, h0, h1, z: cumulative((x0, x1), (2, 1), (h0, h1), z))


@pytest.mark.parametrize("lengths, heights, predicate", [
    ("[1, v, 2]", "[1, 2, 1]", lambda x0, x1, x2, v: cumulative((x0, x1, x2), (1, v, 2), H, 2)),
    ("[1, 2, 2]", "[1, v, 1]", lambda x0, x1, x2, v: cumulative((x0, x1, x2), L, (1, v, 1), 2)),
], ids=["lengths", "heights"])
def test_cumulative_with_variables_and_integers(run, solver, lengths, heights, predicate):
    # the integers are replaced by auxiliary variables (a mix of integers and variables is not possible in XCSP3)
    code = X3 + f"v = Var(dom=range(1, 3))\nsatisfy(Cumulative(origins=x, lengths={lengths}, heights={heights}) <= 2)"
    check(run, solver, code, D3 + [range(1, 3)], predicate)


@pytest.mark.parametrize("lengths, heights, predicate", [
    ("[1, 0, 2]", "[1, 5, 1]", lambda *t: cumulative(t, [1, 0, 2], [1, 5, 1], 2)),
    ("[2, 2, 2]", "[1, 0, 2]", lambda *t: cumulative(t, [2, 2, 2], [1, 0, 2], 2)),
    ("[0, 0, 0]", "[3, 3, 3]", lambda *t: True),
], ids=["length 0", "height 0", "all lengths 0"])
def test_cumulative_with_zeros(run, solver, lengths, heights, predicate):
    # a task of length 0 is never in progress, and a task of height 0 consumes nothing
    check(run, solver, X3 + f"satisfy(Cumulative(origins=x, lengths={lengths}, heights={heights}) <= 2)", D3, predicate)


def test_cumulative_with_variable_lengths_that_can_be_0(run, solver):
    code = arrays(("x", 2, "range(4)"), ("l", 2, "range(3)")) + "satisfy(Cumulative(origins=x, lengths=l, heights=[2, 1]) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(3)] * 2, lambda x0, x1, l0, l1: cumulative((x0, x1), (l0, l1), (2, 1), 2))


def test_cumulative_with_variable_heights_that_can_be_0(run, solver):
    code = arrays(("x", 2, "range(4)"), ("h", 2, "range(3)")) + "satisfy(Cumulative(origins=x, lengths=[2, 2], heights=h) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(3)] * 2, lambda x0, x1, h0, h1: cumulative((x0, x1), (2, 2), (h0, h1), 2))


# ------------------------------------------------------------------------------------------------------- ends

def test_cumulative_with_ends(run, solver):
    code = arrays(("x", 2, "range(4)"), ("e", 2, "range(7)")) + "satisfy(Cumulative(origins=x, lengths=[1, 2], ends=e, heights=[1, 2]) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(7)] * 2, lambda x0, x1, e0, e1: cumulative((x0, x1), (1, 2), (1, 2), 2, ends=(e0, e1)))


def test_cumulative_with_ends_given_by_tasks(run, solver):
    code = arrays(("x", 2, "range(4)"), ("e", 2, "range(7)")) + "satisfy(Cumulative(tasks=[(x[0], 1, e[0], 1), (x[1], 2, e[1], 2)]) <= 2)"
    check(run, solver, code, [range(4)] * 2 + [range(7)] * 2, lambda x0, x1, e0, e1: cumulative((x0, x1), (1, 2), (1, 2), 2, ends=(e0, e1)))


def test_cumulative_with_ends_and_variable_lengths(run, solver):
    code = arrays(("x", 2, "range(3)"), ("l", 2, "range(1, 3)"), ("e", 2, "range(6)")) + \
           "satisfy(Cumulative(origins=x, lengths=l, ends=e, heights=[2, 1]) <= 2)"
    check(run, solver, code, [range(3)] * 2 + [range(1, 3)] * 2 + [range(6)] * 2,
          lambda x0, x1, l0, l1, e0, e1: cumulative((x0, x1), (l0, l1), (2, 1), 2, ends=(e0, e1)))


# ------------------------------------------------------------------------------------------------------- terms

def test_cumulative_with_a_repeated_origin(run, solver):
    code = arrays(("x", 2, "range(4)")) + "satisfy(Cumulative(origins=[x[0], x[0], x[1]], lengths=[1, 2, 2], heights=[1, 1, 1]) <= 2)"
    check(run, solver, code, [range(4)] * 2, lambda a, b: cumulative((a, a, b), L, (1, 1, 1), 2))


def test_cumulative_with_an_origin_being_a_length(run, solver):
    code = arrays(("x", 2, "range(4)")) + "l = Var(dom=range(1, 3))\nsatisfy(Cumulative(origins=x, lengths=[l, x[0]], heights=[1, 1]) <= 1)"
    check(run, solver, code, [range(4)] * 2 + [range(1, 3)], lambda a, b, l: cumulative((a, b), (l, a), (1, 1), 1))


@pytest.mark.parametrize("origins, predicate", [
    ("[x[0], 1, x[2]]", lambda a, b, c: cumulative((a, 1, c), L, H, 2)),
    ("[x[0] + 1, x[1], x[2]]", lambda a, b, c: cumulative((a + 1, b, c), L, H, 2)),
    ("[x[0], x[1] * 2, x[2]]", lambda a, b, c: cumulative((a, b * 2, c), L, H, 2)),
], ids=["integer origin", "expression origin", "mul origin"])
def test_cumulative_with_expressions_and_integers_as_origins(run, solver, origins, predicate):
    check(run, solver, X3 + f"satisfy(Cumulative(origins={origins}, lengths=[1, 2, 2], heights=[1, 2, 1]) <= 2)", D3, predicate)


@pytest.mark.parametrize("lengths, heights, predicate", [
    ("[x[1] % 2 + 1, 2, 2]", "[1, 2, 1]", lambda a, b, c: cumulative((a, b, c), (b % 2 + 1, 2, 2), H, 2)),
    ("[1, 2, 2]", "[1, x[0] % 3, 1]", lambda a, b, c: cumulative((a, b, c), L, (1, a % 3, 1), 2)),
], ids=["expression length", "expression height"])
def test_cumulative_with_expressions_as_lengths_and_heights(run, solver, lengths, heights, predicate):
    check(run, solver, X3 + f"satisfy(Cumulative(origins=x, lengths={lengths}, heights={heights}) <= 2)", D3, predicate)


# ------------------------------------------------------------------------------------------------------- fewer than two tasks

@pytest.mark.parametrize("arguments, height", [
    ("tasks=[(x[0], 1, 3)]", 3), ("tasks=[(x[0], 1, 2)]", 2), ("origins=[x[0]], lengths=[1], heights=[3]", 3),
    ("origins=[x[0]], lengths=[1], heights=[2]", 2), ("origins=x[0], lengths=1, heights=3", 3),
], ids=["tasks above", "tasks below", "origins above", "origins below", "origins as a variable"])
def test_cumulative_with_one_task(run, solver, arguments, height):
    # x[1] < x[2] is posted too, so that the model always has a constraint
    check(run, solver, X3 + f"satisfy(Cumulative({arguments}) <= 2, x[1] < x[2])", D3, lambda a, b, c: height <= 2 and b < c)


@pytest.mark.parametrize("arguments", ["tasks=[(x[0], l, 3)]", "origins=[x[0]], lengths=[l], heights=[3]"], ids=["tasks", "origins"])
def test_cumulative_with_one_task_whose_length_can_be_0(run, solver, arguments):
    # the task is never in progress when its length is 0
    code = X3 + f"l = Var(dom=range(2))\nsatisfy(Cumulative({arguments}) <= 2, x[1] < x[2])"
    check(run, solver, code, D3 + [range(2)], lambda a, b, c, l: l == 0 and b < c)


@pytest.mark.parametrize("arguments", ["tasks=[(x[0], 1, e, 1)]", "origins=[x[0]], lengths=[1], ends=[e], heights=[1]"], ids=["tasks", "origins"])
def test_cumulative_with_one_task_and_its_end(run, solver, arguments):
    # x[0] + 1 = e must still hold
    code = X3 + f"e = Var(dom=range(5))\nsatisfy(Cumulative({arguments}) <= 2, x[1] < x[2])"
    check(run, solver, code, D3 + [range(5)], lambda a, b, c, e: a + 1 == e and b < c)


@pytest.mark.parametrize("arguments", ["tasks=[]", "origins=[], lengths=[], heights=[]"], ids=["tasks", "origins"])
def test_cumulative_without_task(run, solver, arguments):
    check(run, solver, X3 + f"satisfy(Cumulative({arguments}) <= 2, x[0] < x[1])", D3, lambda a, b, c: a < b)


# ------------------------------------------------------------------------------------------------------- with other constraints

def test_cumulative_with_other_constraints(run, solver):
    code = X3 + f"satisfy({C} <= 2, AllDifferent(x), x[0] < x[2])"
    check(run, solver, code, D3, lambda a, b, c: cumulative((a, b, c), L, H, 2) and len({a, b, c}) == 3 and a < c)


def test_two_cumulatives_sharing_variables(run, solver):
    code = X3 + f"satisfy({C} <= 2, Cumulative(origins=x, lengths=[2, 1, 1], heights=[1, 1, 2]) <= 2)"
    check(run, solver, code, D3, lambda *t: cumulative(t, L, H, 2) and cumulative(t, (2, 1, 1), (1, 1, 2), 2))


def test_cumulatives_in_a_group(run, solver):
    # a group (the heights of the third task differ)
    code = X3 + "satisfy([Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, i]) <= 3 for i in range(1, 3)])"
    check(run, solver, code, D3, lambda *t: cumulative(t, L, (1, 2, 1), 3) and cumulative(t, L, (1, 2, 2), 3))


def test_cumulatives_on_the_rows_of_a_matrix(run, solver):
    code = "x = VarArray(size=[2, 2], dom=range(3))\nsatisfy(Cumulative(origins=x[i], lengths=[2, 2], heights=[1, 2]) <= 2 for i in range(2))"
    check(run, solver, code, [range(3)] * 4, lambda a, b, c, d: cumulative((a, b), (2, 2), (1, 2), 2) and cumulative((c, d), (2, 2), (1, 2), 2))


# ------------------------------------------------------------------------------------------------------- examples of the documentation

def test_cumulative_example_project_scheduling(run, solver):
    # first example of the docstring (the domains are reduced)
    code = "s = VarArray(size=4, dom=range(4))\nsatisfy(Cumulative(origins=s, lengths=[3, 2, 2, 1], heights=[2, 1, 3, 2]) <= 4)"
    check(run, solver, code, [range(4)] * 4, lambda *t: cumulative(t, (3, 2, 2, 1), (2, 1, 3, 2), 4))


def test_cumulative_example_minimizing_the_limit(run, solver):
    # second example of the docstring (the domains are reduced)
    r = run("""
        s = VarArray(size=2, dom=range(3))
        d = VarArray(size=2, dom=range(1, 3))
        z = Var(dom=range(5))
        satisfy(Cumulative(origins=s, lengths=d, heights=[2, 1]) <= z)
        minimize(z)
    """, solver=solver)
    assert_optimum(r, brute_force([range(3)] * 2 + [range(1, 3)] * 2 + [range(5)],
                                  lambda s0, s1, d0, d1, z: cumulative((s0, s1), (d0, d1), (2, 1), z)), lambda s0, s1, d0, d1, z: z)


def test_cumulative_example_with_ends(run, solver):
    # third example of the docstring (the domains are reduced)
    r = run("""
        s = VarArray(size=2, dom=range(3))
        e = VarArray(size=2, dom=range(5))
        satisfy(Cumulative(origins=s, lengths=[2, 1], ends=e, heights=[2, 1]) <= 2, Maximum(e) <= 3)
    """, solver=solver)
    assert_solutions(r, brute_force([range(3)] * 2 + [range(5)] * 2,
                                    lambda s0, s1, e0, e1: cumulative((s0, s1), (2, 1), (2, 1), 2, ends=(e0, e1)) and max(e0, e1) <= 3))


# ------------------------------------------------------------------------------------------------------- invalid values

@pytest.mark.parametrize("arguments", [
    "origins=x, lengths=[1, True, 2], heights=[1, 2, 1]",
    "origins=x, lengths=[1, 2, 2], heights=[1, True, 1]",
    "origins=x, lengths=True, heights=1",
    "origins=x, lengths=1, heights=False",
    "tasks=[(x[0], 1, 1), (x[1], True, 2), (x[2], 2, 1)]",
], ids=["Boolean length", "Boolean height", "Boolean lengths", "Boolean heights", "Boolean in a task"])
def test_cumulative_with_booleans(run, arguments):
    # a Boolean is not an integer for PyCSP3 (True is written as is, or confused with 1)
    assert_fails(run(X3 + f"satisfy(Cumulative({arguments}) <= 2)"))


@pytest.mark.parametrize("arguments", [
    "origins=x, lengths=[1, -2, 2], heights=[1, 2, 1]",
    "origins=x, lengths=-1, heights=1",
    "origins=x, lengths=[1, 2, 2], heights=[1, -2, 1]",
    "origins=x, lengths=1, heights=-1",
    "tasks=[(x[0], 1, 1), (x[1], -2, 2), (x[2], 2, 1)]",
], ids=["negative length", "negative lengths", "negative height", "negative heights", "negative length in a task"])
def test_cumulative_with_negative_lengths_or_heights(run, arguments):
    # as for NoOverlap (#340): negative lengths are refused; negative heights are not handled by the solvers
    assert_fails(run(X3 + f"satisfy(Cumulative({arguments}) <= 2)"))


# ------------------------------------------------------------------------------------------------------- invalid arguments

@pytest.mark.parametrize("parameters, message", [
    ("origins=s, lengths=[2, 2, 2]", "The heights of Cumulative() must be given, and cannot be None"),
    ("origins=s, lengths=[2, 2, 2], heights=[1, None, 1]", "The heights of Cumulative() must be given, and cannot be None"),
    ("origins=s, heights=[1, 1, 1]", "The lengths of Cumulative() must be given, and cannot be None"),
    ("origins=s, lengths=[2, None, 2], heights=[1, 1, 1]", "The lengths of Cumulative() must be given, and cannot be None"),
    ("origins=[s[0], None, s[2]], lengths=[2, 2, 2], heights=[1, 1, 1]", "The origins of Cumulative() must be given, and cannot be None"),
    ("lengths=[2, 2, 2], heights=[1, 1, 1]", "The origins of Cumulative() must be given, and cannot be None"),
    ("origins=s, lengths=[2, 2, 2], heights=[1, 1]", "In Cumulative(), the number of heights (2) must be the number of origins (3)"),
    ("origins=s, lengths=[2, 2], heights=[1, 1, 1]", "In Cumulative(), the number of lengths (2) must be the number of origins (3)"),
    ("origins=s, lengths=[2, 2, 2], heights=[1, 1, 1], ends=s[:2]", "In Cumulative(), the number of ends (2) must be the number of origins (3)"),
    ("[(s[0], 2), (s[1], 2), (s[2], 2)]", "A task of Cumulative() must be (origin, length, height) or (origin, length, end, height)"),
    ("[(s[0], 2, 1), (s[1], 2, s[2], 1), (s[2], 2, 1)]", "The tasks of Cumulative() must all have the same size"),
    ("[(s[0], 2, None), (s[1], 2, 1), (s[2], 2, 1)]", "The height of a task must be given in Cumulative()"),
    ("tasks=s", "A task of Cumulative() must be (origin, length, height) or (origin, length, end, height)"),
])
def test_cumulative_invalid_heights_and_sizes(run, parameters, message):
    # found with #90 (tasks without height), moved from test_data.py
    r = run(f"""
        s = VarArray(size=3, dom=range(3))
        satisfy(Cumulative({parameters}) <= 2)
    """)
    assert_fails(r)
    assert message in r.stdout, r.report()


@pytest.mark.parametrize("parameters", ["origins=s, lengths=2, heights=1", "origins=s, lengths=[2, 2, 2], heights=[1, 1, 1], ends=s"])
def test_cumulative_valid_parameters(run, parameters):
    # moved from test_data.py
    r = run(f"""
        s = VarArray(size=3, dom=range(3))
        satisfy(Cumulative({parameters}) <= 2)
    """)
    assert r.ok and r.xml.find("constraints/cumulative") is not None, r.report()


@pytest.mark.parametrize("arguments", [
    "x, lengths=[1, 2, 2], heights=[1, 2, 1]",
    "tasks=[(x[0], 1, 1), (x[1], 2, 2)], origins=x",
    "tasks=[(x[0], 1, 1), (x[1], 2, 2)], heights=[1, 2]",
    "tasks=5",
    "tasks=None, origins=None, lengths=None, heights=None",
    "origins=5, lengths=1, heights=1",
    "origins=x, lengths='a', heights=[1, 2, 1]",
    "origins=x, lengths=[1.5, 2, 2], heights=[1, 2, 1]",
    "origins=x, lengths=[1, 2, 2], heights=[1, 2, 1.5]",
    "origins=x, lengths=[1, 2, 2], ends=[e[0], None, e[2]], heights=[1, 2, 1]",
], ids=["origins positional", "tasks and origins", "tasks and heights", "integer tasks", "nothing", "integer origins", "string lengths",
        "float length", "float height", "None in ends"])
def test_cumulative_with_invalid_arguments(run, arguments):
    r = run(X3 + arrays(("e", 3, "range(8)")) + f"satisfy(Cumulative({arguments}) <= 2)")
    assert_fails(r)
    if "None," in arguments:
        assert "the number of ends" not in r.stdout, r.report()  # the None is not a missing end


@pytest.mark.parametrize("constraint", [C, C + " <= 2.5", C + " <= None", "Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=5)",
                                        "Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=('le', 2)) <= 3"],
                         ids=["no condition", "float limit", "None limit", "integer condition", "two conditions"])
def test_cumulative_with_an_invalid_condition(run, constraint):
    assert_fails(run(X3 + f"satisfy({constraint})"))


@pytest.mark.parametrize("constraint", [C + " + 1 <= 3", "Sum(x) + (" + C + " <= 2) <= 5", "x[0] + " + C + " <= 3"],
                         ids=["plus an integer", "in a sum", "added to a variable"])
def test_cumulative_as_an_arithmetic_term(run, constraint):
    # a component Cumulative has no value: an explicit error is expected
    assert_fails(run(X3 + f"satisfy({constraint})"))


@pytest.mark.parametrize("ends", ["[e[0] + 1, e[1], e[2]]", "[e[0], 3, e[2]]"], ids=["expression", "integer"])
def test_cumulative_with_ends_being_expressions_or_integers(run, ends):
    # as for the origins, an auxiliary variable is expected for an integer or an expression
    r = run(X3 + arrays(("e", 3, "range(8)")) + f"satisfy(Cumulative(origins=x, lengths=[1, 2, 2], ends={ends}, heights=[1, 2, 1]) <= 2)")
    assert r.ok, r.report()
    assert r.xml.find("constraints//cumulative/ends") is not None, r.report()


def test_cumulative_as_an_objective(run):
    # type="cumulative" is not a type of objective in XCSP3 (ACE and CHOCO fail with a NullPointerException): an explicit error is expected
    r = run(X3 + f"minimize({C})")
    assert_fails(r)


# ------------------------------------------------------------------------------------------------------- logical expressions

@pytest.mark.parametrize("constraint", ["~(" + C + " <= 2)", "(" + C + " <= 2) | (z == 1)", "(" + C + " <= 2) & (z == 1)",
                                        "imply(z == 1, " + C + " <= 2)", "iff(z == 1, " + C + " <= 2)"],
                         ids=["not", "or", "and", "imply", "iff"])
def test_cumulative_in_logical_expressions(run, constraint):
    # without the option -use_meta, an explicit error is given
    r = run(X3 + f"z = Var(dom=range(3))\nsatisfy({constraint})")
    assert_fails(r)
    assert "cannot be in a logical expression" in r.stdout, r.report()


@pytest.mark.parametrize("constraint, tag", [("~(" + C + " <= 2)", "not"), ("(" + C + " <= 2) | (z == 1)", "or"), ("(" + C + " <= 2) & (z == 1)", "and"),
                                             ("imply(z == 1, " + C + " <= 2)", "ifThen"), ("iff(z == 1, " + C + " <= 2)", "iff")],
                         ids=["not", "or", "and", "imply", "iff"])
def test_cumulative_in_logical_expressions_with_use_meta(run, constraint, tag):
    # with the option -use_meta, a meta-constraint is built
    r = run(X3 + f"z = Var(dom=range(3))\nsatisfy({constraint})", args=["-use_meta"])
    assert r.ok, r.report()
    assert r.xml.find(f"constraints/{tag}/cumulative") is not None, r.report()


# ------------------------------------------------------------------------------------------------------- XCSP3

@pytest.mark.parametrize("constraint, origins, lengths, ends, heights, condition", [
    (C + " <= 2", "x[]", "1 2 2", None, "1 2 1", "(le,2)"),
    ("Cumulative(origins=x, lengths=2, heights=1) <= 2", "x[]", "2x3", None, "1x3", "(le,2)"),
    ("Cumulative(origins=x, lengths=l, heights=h) <= z", "x[]", "l[]", None, "h[]", "(le,z)"),
    ("Cumulative(origins=x, lengths=[1, 2, 2], ends=e, heights=[1, 2, 1]) <= 2", "x[]", "1 2 2", "e[]", "1 2 1", "(le,2)"),
    ("Cumulative(tasks=[(x[0], 1, e[0], 1), (x[1], 2, e[1], 2), (x[2], 2, e[2], 1)]) <= 2", "x[]", "1 2 2", "e[]", "1 2 1", "(le,2)"),
    ("Cumulative([Task(x[i], 2, 1) for i in range(3)]) <= 2", "x[]", "2x3", None, "1x3", "(le,2)"),
    (C + " < 3", "x[]", "1 2 2", None, "1 2 1", "(lt,3)"),
    ("2 >= " + C, "x[]", "1 2 2", None, "1 2 1", "(le,2)"),
    ("z >= " + C, "x[]", "1 2 2", None, "1 2 1", "(le,z)"),
    ("Cumulative(origins=[x[2], x[0]], lengths=[1, 2], heights=[1, 2]) <= 2", "x[2] x[0]", "1 2", None, "1 2", "(le,2)"),
])
def test_xcsp3_cumulative(run, constraint, origins, lengths, ends, heights, condition):
    r = run(X3 + arrays(("l", 3, "range(3)"), ("h", 3, "range(1, 3)"), ("e", 3, "range(8)")) + f"z = Var(dom=range(4))\nsatisfy({constraint})")
    assert r.ok, r.report()
    c = r.xml.find("constraints/cumulative")
    assert c is not None, r.report()
    assert [_text(c.find(tag)) for tag in ("origins", "lengths", "ends", "heights", "condition")] == [origins, lengths, ends, heights, condition], r.report()


@pytest.mark.parametrize("constraint", [
    C + " >= 1", C + " > 0", C + " == 2", C + " != 2", C + " in range(3)", C + " not in {1, 2}", "z == " + C, C + " >= z",
    "Cumulative(origins=x, lengths=[1, 2, 2], ends=e, heights=[1, 2, 1]) >= 1", "Cumulative(origins=x, lengths=l, heights=h) != 2",
    "Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, 1], condition=('ge', 1))",
])
def test_xcsp3_cumulative_decomposed(run, constraint):
    # with a condition other than lt and le, no constraint cumulative is written, but its decomposition (#354)
    r = run(X3 + arrays(("l", 3, "range(3)"), ("h", 3, "range(1, 3)"), ("e", 3, "range(8)")) + f"z = Var(dom=range(4))\nsatisfy({constraint})")
    assert r.ok, r.report()
    assert r.xml.find(".//cumulative") is None and r.xml.find(".//sum") is not None, r.report()


@pytest.mark.parametrize("condition", ["== 1", "== 0", "in {0, 1}"])
def test_xcsp3_cumulative_decomposed_never_satisfied(run, condition):
    # the cumulated height is at least 2 at the start of the second task (height 2): a single false constraint, without auxiliary variable
    r = run(X3 + f"satisfy({C} {condition})")
    assert r.ok and "trivially false" in r.stdout, r.report()
    assert [e.tag for e in r.xml.find("constraints")] == ["extension"] and r.xml.find("variables/array[@id='aux_gb']") is None, r.report()


def test_xcsp3_cumulative_decomposed_at_its_time_points(run):
    # an auxiliary variable for the cumulated height at the smallest possible origin 0 and at the end of each task, but not at the starts (a task
    # being in progress at its start, the cumulated height is at least 1 there); the end x[i] + 2 can be the end 5 of the horizon, not a time point
    r = run(X3 + f"satisfy({C} >= 1)")
    assert r.ok, r.report()
    groups = {_text(g.find("intension")): [_text(a) for a in g.findall("args")] for g in r.xml.iter("group")}
    assert groups == {"ge(%0,1)": ["aux_gb[0]", "aux_gb[1]"], "or(ge(add(%0,2),5),ge(%1,1))": ["x[1] aux_gb[2]", "x[2] aux_gb[3]"]}, r.report()
    assert [_text(c.find("list")) for c in r.xml.iter("sum")][0] == "le(x[0],0) le(x[1],0) le(x[2],0)", r.report()
    assert [_text(c.find("condition")) for c in r.xml.iter("sum")] == [f"(eq,aux_gb[{i}])" for i in range(4)], r.report()


def test_xcsp3_cumulatives_in_a_group(run):
    r = run(X3 + "satisfy([Cumulative(origins=x, lengths=[1, 2, 2], heights=[1, 2, i]) <= 2 for i in range(1, 3)])")
    assert r.ok, r.report()
    g = r.xml.find("constraints/group")
    assert g is not None and g.find("cumulative") is not None and len(g.findall("args")) == 2, r.report()


def test_xcsp3_cumulative_with_the_option_mini(run):
    # cumulative is not in the scope of the mini-tracks (intension, extension, allDifferent, sum, element): it is kept as is
    r = run(X3 + f"satisfy({C} <= 2)", args=["-mini"])
    assert r.ok and r.xml.find("constraints/cumulative") is not None, r.report()


@pytest.mark.parametrize("arguments, tag", [("tasks=[(x[0], 1, 3)]", None), ("origins=[x[0]], lengths=[1], heights=[3]", None),
                                            ("tasks=[]", None), ("origins=[], lengths=[], heights=[]", None)],
                         ids=["one task", "one origin", "no task", "no origin"])
def test_xcsp3_cumulative_with_fewer_than_two_tasks(run, arguments, tag):
    # XCSP3 requires at least two tasks (|X| >= 2): no constraint cumulative is written
    r = run(X3 + f"satisfy(Cumulative({arguments}) <= 2)")
    assert r.ok, r.report()
    assert r.xml.find("constraints/cumulative") is None, r.report()
