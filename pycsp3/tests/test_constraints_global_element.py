"""
Tests of the constraint Element of the section Constraints (Global) of the API (https://pycsp.org/documentation/api/constraints-global/#Element):
expressions of the form x[i] (a list of variables or of integers indexed by a variable, or an expression), m[i][j] (a matrix indexed by two
variables), with conditions given by operators, as terms of expressions and of other constraints, in groups of constraints, in logical
expressions and in objectives; the constraint Element without index (member), written v in x; lists of identical integers; and an index
(variable or expression) that can take a value outside the indexes of the list, which is restricted to the indexes of the list, with a warning
unless -force_element_index is given, or makes its Boolean context false in a logical expression.

Each constraint is solved with ACE, CHOCO and COSOCO, all the solutions being compared with the ones computed by brute force.
According to XCSP3-core, element(X, i, (op, k)) holds iff X[i] op k, X being a list of (at least two) integer variables or integers (in that
case, the condition contains a variable), the first index being 0; element(X, v) (without index) holds iff v is equal to one variable of X;
element-matrix(M, <i, j>, (op, k)) holds iff M[i][j] op k. When all the integers of X are equal to the same integer c, and i can only take
indexes of X, element(X, i, (op, k)) holds iff c op k.
"""

import pytest

from harness import assert_fails, assert_optimum, assert_solutions, brute_force, bug, bug_for

# Known bugs of the solvers
CHOCO_DUPLICATES = ("CHOCO 4.10.15-beta (embedded in PyCSP3) gives solutions several times for a count or a sum of Boolean expressions "
                    "guarded by in(...), which the newest CHOCO (develop build) does not (not reported)")
CHOCO_MATRIX = ("CHOCO 4.10.15-beta (embedded in PyCSP3) misses solutions of element on a matrix of variables, except with (eq,k) and (ne,k), "
                "fixed in CHOCO 6.0.2 (not reported)")
EMPTY_SUPPORTS = ("(to be reported) ACE and CHOCO fail on a table with an empty set of supports, recognized as false by the parser "
                  "(buildCtrFalse(): RuntimeException: Constraint with only conflicts)")
COSOCO_ROWS = "xcsp3team/cosoco#82: cosoco fails on a matrix given by explicit rows (Matrix variable (x does not exist)"
ACE_NOOVERLAP_2D = "(to be reported) ACE gives solutions several times for noOverlap in two dimensions, and fails with a variable length"
COSOCO_NOOVERLAP_2D = ("(to be reported) cosoco gives solutions several times for noOverlap in two dimensions, and fails with a variable length "
                       "(Solution Error: Disjunctive2DVar is not valid)")
NOOVERLAP_2D_ZERO = ("noOverlap in two dimensions with variable lengths that can be 0 (zeroIgnored=false) is not supported by the solvers "
                     "(ACE: unimplemented case, CHOCO: UNSUPPORTED, cosoco: not yet supported)")
COSOCO_CLAUSE = "cosoco does not handle clause (Clause constraint not yet supported, s UNSUPPORTED)"
COSOCO_IN_SET = ("xcsp3team/cosoco#113: cosoco crashes (segmentation fault) on a disjunction (or an implication) containing in(v,set(...)) with "
                 "variables in the set (CosocoCallbacks::createArrays() takes each element of the set as a constant)")

# a list of identical integers c, an index i and a variable v (in the predicates: t[0] for i, t[1] for v)
C3 = "c = cp_array([2, 2, 2])\ni = Var(dom=range(3))\nv = Var(dom=range(5))\n"
DC = [range(3), range(5)]
ACE_EQ = ("xcsp3team/ACE#26: ACE gives wrong solutions for nValues with the condition (eq,k), 1 < k < |X|, and fails when the variables have "
          "different types of domains")
ACE_NOTIN_INTERVAL = ("xcsp3team/ACE#36: ACE gives the solutions of (in,a..b) for element with (notin,a..b) (Problem.postExprSubjectToCondition() "
                      "ignores the operator of an interval)")
ACE_MEMBER = ("xcsp3team/ACE#36: ACE gives wrong solutions for element without index (member) with a variable as value (Table.starredMember() puts "
              "the value first, whereas the scope has the list first)")
ACE_INDEX_AS_VALUE = "xcsp3team/ACE#36: ACE gives wrong solutions for element on a list of integers or on a matrix when the index is also the value"
ACE_REPEATED = "xcsp3team/ACE#36: ACE fails without message on element when a variable appears several times in the list (ERROR: i=j x=...)"
ACE_SAME_INDEXES = ("xcsp3team/ACE#36: ACE fails without message on element on a non-square matrix when the same variable is the index of the "
                    "row and of the column")
COSOCO_NOTIN = ("xcsp3team/cosoco#106: cosoco crashes (segmentation fault) on element with (notin,S): the case notin is missing in "
                "buildConstraintElement()")
COSOCO_IN_INTERVAL = "xcsp3team/cosoco#106: cosoco crashes (segmentation fault) on element with (in,a..b): the interval is read as an empty set"
COSOCO_MATRIX_VALUE = ("xcsp3team/cosoco#106: cosoco crashes (segmentation fault) on element on a matrix of integers with an integer as value (the "
                       "parser gives the integer as a variable)")
COSOCO_INDEX_IN_LIST = ("xcsp3team/cosoco#106: cosoco misses solutions of element when the index is in the list (ElementConstant::filter() removes the "
                        "value from the index instead of the position of the index)")
COSOCO_REPEATED = "xcsp3team/cosoco#106: cosoco gives wrong solutions for element when a variable appears several times in the list"
COSOCO_MATRIX_CONSTANT = ("xcsp3team/cosoco#106: cosoco gives a Solution Error for element on a non-square matrix of variables with an integer as value "
                          "(ElementMatrixConstant::isSatisfiedBy() multiplies the row by the number of rows)")
COSOCO_INDEX_AS_VALUE = "xcsp3team/cosoco#106: cosoco gives a Solution Error for element on a list of integers when the index is also the value"
CHOCO_MEMBER = ("chocoteam/choco-solver#1270: CHOCO finds solutions several times for element without index (member), also with CHOCO 6.0.2 "
                "and the develop version (an index variable is introduced)")
CHOCO_INTERVAL = ("CHOCO 4.10.15-beta (embedded in PyCSP3) and CHOCO 6.0.2 find wrong solutions for element with (in,a..b) and (notin,a..b), "
                  "fixed in the develop version of CHOCO (4e5f043, not reported)")
# The cases that a solver says it does not handle (not reported)
COSOCO_UNSUPPORTED_MEMBER = "cosoco does not handle element without index (member) (s UNSUPPORTED)"
COSOCO_UNSUPPORTED_MATRIX = ("cosoco does not handle element on a matrix with a condition other than eq (not yet supported, s UNSUPPORTED), "
                             "nor a variable given twice (as the two indexes, or as index and value: badly defined)")
COSOCO_UNSUPPORTED_NOTIN_INTERVAL = "cosoco does not handle element with (notin,a..b) (not yet implemented, s UNSUPPORTED)"
UNSUPPORTED = (COSOCO_UNSUPPORTED_MEMBER, COSOCO_UNSUPPORTED_MATRIX, COSOCO_UNSUPPORTED_NOTIN_INTERVAL)
# a list of 3 variables x, an index i and a variable v (in the predicates: t[:3] for x, t[3] for i, t[4] for v)
X3V = "x = VarArray(size=3, dom=range(4))\ni = Var(dom=range(3))\nv = Var(dom=range(5))\n"
# a list of 4 integers t, an index i and a variable v (in the predicates: t[0] for i, t[1] for v)
T4V = "t = cp_array([3, 0, 2, 0])\ni = Var(dom=range(4))\nv = Var(dom=range(5))\n"
T = (3, 0, 2, 0)
# a matrix m of 2 x 3 variables, two indexes j and k, and a variable v (in the predicates: t[:6] for m, t[6] for j, t[7] for k, t[8] for v)
MJK = "m = VarArray(size=[2, 3], dom=range(2))\nj = Var(dom=range(2))\nk = Var(dom=range(3))\nv = Var(dom=range(3))\n"
CONDITIONS_MARKS = {
    "x[i] in range(1, 3)": {"CHOCO": CHOCO_INTERVAL, "COSOCO": COSOCO_IN_INTERVAL},
    "x[i] not in range(1, 3)": {"ACE": ACE_NOTIN_INTERVAL, "CHOCO": CHOCO_INTERVAL, "COSOCO": COSOCO_UNSUPPORTED_NOTIN_INTERVAL},
    "x[i] not in {1, 3}": {"COSOCO": COSOCO_NOTIN},
    "x[i] not in [0, 3]": {"COSOCO": COSOCO_NOTIN},
    "x[i] not in {2}": {"COSOCO": COSOCO_NOTIN},
}
INTEGERS_MARKS = {
    "t[i] == i": {"ACE": ACE_INDEX_AS_VALUE, "COSOCO": COSOCO_INDEX_AS_VALUE},
    "t[i] == 7": {"ACE": EMPTY_SUPPORTS, "CHOCO": EMPTY_SUPPORTS},  # the constraint false, posted by a table with an empty set of supports
}
MATRIX_MARKS = {
    "m[j][k] == v": {"CHOCO": CHOCO_MATRIX},
    "m[j][k] == 1": {"COSOCO": COSOCO_MATRIX_CONSTANT},
    "m[j][k] != 1": {"COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] != v": {"CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] < v": {"CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] >= v": {"CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] > 0": {"COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] in {1, 2}": {"COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] in range(1, 3)": {"CHOCO": CHOCO_INTERVAL, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] not in {0}": {"CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "v == m[j][k]": {"CHOCO": CHOCO_MATRIX},
    "m[j][k] == j": {"ACE": ACE_INDEX_AS_VALUE, "CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] == m[0][0]": {"CHOCO": CHOCO_MATRIX},
    "m[j][k] == v - 1": {"CHOCO": CHOCO_MATRIX},
    "m[j, k] == v": {"CHOCO": CHOCO_MATRIX},
    "m[j][2 - k] == v": {"CHOCO": CHOCO_MATRIX},
    "m[1 - j][k] == v": {"CHOCO": CHOCO_MATRIX},
    "m[j][j] == v": {"ACE": ACE_SAME_INDEXES, "CHOCO": CHOCO_MATRIX, "COSOCO": COSOCO_UNSUPPORTED_MATRIX},
    "m[j][k] + v == 2": {"CHOCO": CHOCO_MATRIX},
}
IDX2 = ("x = Var(range(4))\nstart = cp_array([0, 2])\nif not variant():\n    satisfy(If(x >= 2, Then=start[x - 2] == 2))\nelif variant('aux1'):\n"
        "    satisfy(If(x >= 2, Then=[(y := Var()) == x - 2, start[y] == 2]))\nelse:\n    y = Var()\n    satisfy(If(x >= 2, Then=[y == x - 2, start[y] == 2]))")
IDX3 = ("x = Var(range(4))\nstart = cp_array([0, 2])\nif not variant():\n    satisfy(If(x < 2, Then=start[x] == 2))\nelif variant('aux1'):\n"
        "    satisfy(If(x < 2, Then=[(aux := Var()) == x, start[aux] == 2]))\nelse:\n    aux = Var()\n    satisfy(If(x < 2, Then=[aux == x, start[aux] == 2]))")

def check(run, solver, code, domains, predicate, args=()):
    r = run(code, solver=solver, args=args)
    assert_solutions(r, brute_force(domains, predicate))
    return r


# the constraints always false (a table with an empty set of supports is posted)
ALWAYS_FALSE = ("c[i] == 3", "c[i] != 2", "c[i] not in {1, 2}", "~(c[i] == 2)", "m[j, k] == 3")


def check_with_v(run, solver, request, code, constraint, domains, predicate, iv, args=(), empty_supports=True):
    # v != 4 is posted too, so that the model has a constraint (and is solved) when the constraint is always true (t[iv] for v); a constraint
    # always false gives a table with an empty set of supports, unless the index can be outside the list (the constant is then an auxiliary variable)
    if empty_supports and constraint in ALWAYS_FALSE:
        bug_for(request, ("ACE", "CHOCO"), EMPTY_SUPPORTS)
    check(run, solver, code + f"satisfy(v != 4, {constraint})", domains, lambda *t: t[iv] != 4 and predicate(*t), args)


@pytest.mark.parametrize("constraint, predicate", [
    ("c[i] == v", lambda *t: t[1] == 2),
    ("c[i] != v", lambda *t: t[1] != 2),
    ("c[i] < v", lambda *t: 2 < t[1]),
    ("c[i] + v == 5", lambda *t: t[1] == 3),
    ("-c[i] + v == 0", lambda *t: t[1] == 2),
    ("c[i] == 2", lambda *t: True),
    ("c[i] == 3", lambda *t: False),
    ("c[i] != 2", lambda *t: False),
    ("c[i] < 3", lambda *t: True),
    ("c[i] in {1, 2}", lambda *t: True),
    ("c[i] not in {1, 2}", lambda *t: False),
])
def test_element_on_identical_integers(run, solver, request, constraint, predicate):
    check_with_v(run, solver, request, C3, constraint, DC, predicate, 1)


@pytest.mark.parametrize("constraint, predicate", [
    ("(c[i] == v) | (v == 0)", lambda *t: t[1] in (0, 2)),
    ("(c[i] == 2) | (v == 1)", lambda *t: True),
    ("(c[i] == 3) | (v == 1)", lambda *t: t[1] == 1),
    ("~(c[i] == 2)", lambda *t: False),
    ("If(v == 1, Then=c[i] == 3)", lambda *t: t[1] != 1),
])
def test_element_on_identical_integers_in_logical_expressions(run, solver, request, constraint, predicate):
    check_with_v(run, solver, request, C3, constraint, DC, predicate, 1)


@pytest.mark.parametrize("constraint, predicate", [
    ("x[c[i]] == 1", lambda *t: t[4] == 1),
    ("c[i] in x", lambda *t: 2 in t[2:]),
    ("v in [c[i], 4]", lambda *t: t[1] in (2, 4)),
    ("AllDifferent(c[i], v)", lambda *t: t[1] != 2),
    ("Count(x, value=c[i]) == 1", lambda *t: t[2:].count(2) == 1),
    ("Sum([c[i], v]) == 4", lambda *t: t[1] == 2),
    ("Sum(x) == c[i]", lambda *t: sum(t[2:]) == 2),
])
def test_element_on_identical_integers_as_a_term(run, solver, constraint, predicate):
    # the element is used as an integer: index of another list, value of a member, term of a global constraint (t[2:] for x)
    check(run, solver, C3 + f"x = VarArray(size=3, dom=range(3))\nsatisfy({constraint})", DC + [range(3)] * 3, predicate)


# an index j of rows, an index k of columns and a variable v (in the predicates: t[0] for j, t[1] for k, t[2] for v)
JKV = "j = Var(dom=range(2))\nk = Var(dom=range(3))\nv = Var(dom=range(5))\n"
DM = [range(2), range(3), range(5)]


@pytest.mark.parametrize("matrix, constraint, predicate", [
    ("[[2, 2, 2], [2, 2, 2]]", "m[j][k] == v", lambda *t: t[2] == 2),
    ("[[2, 2, 2], [2, 2, 2]]", "m[j][k] == 2", lambda *t: True),
    ("[[2, 2, 2], [2, 2, 2]]", "m[j, k] == 3", lambda *t: False),
    ("[[1, 2, 3], [1, 2, 3]]", "m[j][k] == v", lambda *t: t[2] == t[1] + 1),  # identical rows, whose integers are different
])
def test_element_on_a_matrix_of_identical_integers(run, solver, request, matrix, constraint, predicate):
    check_with_v(run, solver, request, f"m = cp_array({matrix})\n" + JKV, constraint, DM, predicate, 2)


def test_element_on_a_list_of_one_integer(run, solver, request):
    check_with_v(run, solver, request, "c = cp_array([2])\nk = Var(dom={0})\nv = Var(dom=range(5))\n", "c[k] == 2", [[0], range(5)], lambda *t: True, 1)


@pytest.mark.parametrize("objective, function", [
    ("minimize(c[i])", lambda *t: 2),
    ("minimize(c[i] + v)", lambda *t: 2 + t[1]),
])
def test_element_on_identical_integers_as_objective(run, solver, objective, function):
    # c[i] is the constant 2: the optimum is 2, or there is nothing to optimize (as for the other constants of PyCSP3, #221)
    r = run(C3 + "satisfy(v != 0)\n" + objective, solver=solver)
    if "there is nothing to optimize" in r.stdout:
        assert "The objective is the constant 2: there is nothing to optimize" in r.stdout, r.report()
    else:
        assert_optimum(r, brute_force(DC, lambda *t: t[1] != 0), function)


# an element on a matrix as objective, replaced by an auxiliary variable as an element on a list (#290)
# (in the predicates: t[0..5] for m, t[6] for j, t[7] for k, t[8] for v)
MJK = "m = VarArray(size=[2, 3], dom=range(2))\nj = Var(dom=range(2))\nk = Var(dom=range(3))\nv = Var(dom=range(3))\n"
DMJK = [range(2)] * 6 + [range(2), range(3), range(3)]


def mjk(t):
    return t[3 * t[6] + t[7]]


@pytest.mark.parametrize("objective, function", [
    ("maximize(m[j][k])", lambda *t: mjk(t)),
    ("minimize(m[j, k])", lambda *t: mjk(t)),
    ("minimize(m[j][k] + v)", lambda *t: mjk(t) + t[8]),
    ("maximize(u[j][k])", lambda *t: ((1, 4, 2), (3, 0, 5))[t[6]][t[7]]),
    ("minimize(u[j][k])", lambda *t: ((1, 4, 2), (3, 0, 5))[t[6]][t[7]]),
])
def test_element_on_a_matrix_as_objective(run, solver, request, objective, function):
    if "m[j" in objective:
        bug_for(request, "CHOCO", CHOCO_MATRIX)
    r = run(MJK + "u = cp_array([[1, 4, 2], [3, 0, 5]])\nsatisfy(m[0][0] != m[1][1], v != 1, k != 1)\n" + objective, solver=solver)
    assert_optimum(r, brute_force(DMJK, lambda *t: t[0] != t[4] and t[8] != 1 and t[7] != 1), function,
                   maximize=objective.startswith("maximize"))


@pytest.mark.parametrize("objective", ["maximize(m[j][k])", "minimize(t[j][k])", "maximize(m[j, k])", "maximize(m[j][k] + v)"])
def test_xcsp3_element_on_a_matrix_as_objective(run, objective):
    # there is no objective of type element in XCSP3: the element is replaced by an auxiliary variable (#290)
    r = run(MJK + "t = cp_array([[1, 2, 3], [4, 5, 6]])\n" + objective)
    assert r.ok, r.report()
    o = r.xml.find("objectives")[0]
    assert o.get("type") in (None, "expression") and o.find("matrix") is None, r.report()
    assert r.xml.find("constraints/element/matrix") is not None, r.report()


# the element of a list of 0/1 terms (variables or integers) is a Boolean, replaced by an auxiliary variable in logical operations (#291)
# (in the predicates: t[0..2] for b, t[3] for i)
B3 = "b = VarArray(size=3, dom={0, 1})\ni = Var(dom=range(3))\n"
DB3 = [range(2)] * 3 + [range(3)]


@pytest.mark.parametrize("constraint, predicate", [
    ("b[i]", lambda *t: t[t[3]] == 1),
    ("cp_array([0, 1, 1])[i]", lambda *t: t[3] > 0),
    ("b[i] | b[2 - i]", lambda *t: t[t[3]] == 1 or t[2 - t[3]] == 1),
    ("b[i] & b[2 - i]", lambda *t: t[t[3]] == 1 and t[2 - t[3]] == 1),
    ("b[i] & (b[0] == 0)", lambda *t: t[t[3]] == 1 and t[0] == 0),
    ("(b[0] == 0) | b[i]", lambda *t: t[0] == 0 or t[t[3]] == 1),
    ("b[0] | b[i]", lambda *t: t[0] == 1 or t[t[3]] == 1),
    ("~b[i]", lambda *t: t[t[3]] == 0),
    ("~b[i] | b[0]", lambda *t: t[t[3]] == 0 or t[0] == 1),
    ("b[i] ^ b[0]", lambda *t: t[t[3]] != t[0]),
    ("b[0] ^ b[i]", lambda *t: t[t[3]] != t[0]),
    ("imply(b[0], b[i])", lambda *t: t[0] == 0 or t[t[3]] == 1),
    ("cp_array([0, 1, 1])[i] | b[0]", lambda *t: t[3] > 0 or t[0] == 1),
    ("~cp_array([0, 1, 1])[i]", lambda *t: t[3] == 0),
    ("Maximum(b[1:]) | (b[0] == 1)", lambda *t: t[1] == 1 or t[2] == 1 or t[0] == 1),
    ("(b[0] == 1) | Maximum(b[1:])", lambda *t: t[1] == 1 or t[2] == 1 or t[0] == 1),
    ("~Minimum(b) & b[i]", lambda *t: 0 in t[:3] and t[t[3]] == 1),
])
def test_element_on_01_terms_in_logical_expressions(run, solver, constraint, predicate):
    check(run, solver, B3 + f"satisfy({constraint})", DB3, predicate)


@pytest.mark.parametrize("constraint", ["x[i]", "x[i] | (v == 1)", "(v == 1) | x[i]", "(v == 1) & x[i]", "~x[i]", "x[i] ^ b[0]", "b[0] ^ x[i]",
                                        "(v == 1) ^ x[i]", "~cp_array([0, 2, 1])[i]", "Sum(b) | (v == 1)", "(v == 1) | Sum(b)", "~Sum(b)"])
def test_component_not_01_in_logical_expressions_message(run, constraint):
    # a component whose values are not 0/1 is not a Boolean: an explicit message instead of a TypeError or an assert without message
    r = run(B3 + "x = VarArray(size=3, dom=range(3))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})")
    assert not r.ok and "is not a constraint: it must be subject to a condition" in r.stdout + r.stderr, r.report()


@pytest.mark.parametrize("constraint, predicate", [
    ("v in [x[0], x[1]]", lambda *t: t[3] in t[:2]),
    ("v in [x[0], 2]", lambda *t: t[3] in (t[0], 2)),
    ("v not in [x[0], 2]", lambda *t: t[3] not in (t[0], 2)),
    ("v + 1 in [x[0], 2]", lambda *t: t[3] + 1 in (t[0], 2)),
    ("v in L", lambda *t: t[3] in (t[0], 2)),
    ("v in [x[0], x[1], x[2], 4]", lambda *t: t[3] in t[:3] + (4,)),
    ("v in [2, x[0]]", lambda *t: t[3] in (2, t[0])),
    ("v not in [2, x[0]]", lambda *t: t[3] not in (2, t[0])),
    ("v in (2, x[0], x[1])", lambda *t: t[3] in (2, t[0], t[1])),
    ("v in M", lambda *t: t[3] in (2, t[0])),
    ("v not in M", lambda *t: t[3] not in (2, t[0])),
])
def test_element_member_of_a_list_written_literally(run, solver, constraint, predicate):
    # Python changes into a tuple a list given literally on the right of 'in' (t[:3] for x, t[3] for v); an integer first (#286)
    check(run, solver, f"x = VarArray(size=3, dom=range(4))\nv = Var(dom=range(5))\nL = [x[0], 2]\nM = [2, x[0]]\nsatisfy({constraint})",
          [range(4)] * 3 + [range(5)], predicate)


@pytest.mark.parametrize("constraint, expected", [
    ("v in [x[0], 2]", "in(v,set(2,x[0]))"),
    ("v in [2, x[0]]", "in(v,set(2,x[0]))"),
    ("v not in [x[0], 2]", "notin(v,set(2,x[0]))"),
    ("v in [x[2], 3, x[0], 1, x[1]]", "in(v,set(1,3,x[0],x[1],x[2]))"),
    ("v in {x[1], 2, x[0]}", "in(v,set(2,x[0],x[1]))"),
])
def test_xcsp3_member_of_variables_and_integers(run, constraint, expected):
    # the integers in increasing order, then the variables by their names, without comparing an integer with a variable (no warning, #286)
    for _ in range(3):  # the order of a set of Python objects can change from one run to another
        r = run(f"x = VarArray(size=3, dom=range(4))\nv = Var(dom=range(5))\nsatisfy({constraint})")
        assert r.ok and "Warning" not in r.stdout + r.stderr, r.report()
        assert "".join(r.xml.find("constraints/intension").text.split()) == expected, r.report()


@pytest.mark.parametrize("constraint, predicate", [
    ("v + 1 in x", lambda *t: t[3] + 1 in t[:3]),
    ("v + 1 not in x", lambda *t: t[3] + 1 not in t[:3]),
    ("abs(v - 1) in x[:2]", lambda *t: abs(t[3] - 1) in t[:2]),
    ("v in m", lambda *t: t[3] in t[:3]),
    ("v in [x[:1], x[1:]]", lambda *t: t[3] in t[:3]),
    ("v in (x[:1], x[1:])", lambda *t: t[3] in t[:3]),
    ("v not in [x[:1], x[1:]]", lambda *t: t[3] not in t[:3]),
    ("1 in [x[:1], x[1:]]", lambda *t: 1 in t[:3]),
    ("v + 1 in [x[:1], x[1:]]", lambda *t: t[3] + 1 in t[:3]),
])
def test_element_member_of_an_expression_or_of_a_two_dimensional_list(run, solver, constraint, predicate):
    # an expression is replaced by an auxiliary variable, and the variables of a two-dimensional list are considered (#287)
    check(run, solver, f"x = VarArray(size=3, dom=range(2))\nv = Var(dom=range(3))\nm = [x[:1], x[1:]]\nsatisfy({constraint})",
          [range(2)] * 3 + [range(3)], predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("v in y", lambda *t: t[3] in t[:3]),
    ("v not in y", lambda *t: t[3] not in t[:3]),
    ("1 in y", lambda *t: 1 in t[:3]),
    ("0 not in y", lambda *t: 0 not in t[:3]),
    ("v + 1 in y", lambda *t: t[3] + 1 in t[:3]),
])
def test_element_member_of_a_two_dimensional_array(run, solver, constraint, predicate):
    # the variables of a two-dimensional array of variables are considered (#287)
    check(run, solver, f"y = VarArray(size=[3, 1], dom=range(2))\nv = Var(dom=range(3))\nsatisfy({constraint})", [range(2)] * 3 + [range(3)], predicate)


@pytest.mark.parametrize("constraint, scope, value", [
    ("v + 1 in x", "x[]", "aux_gb[0]"),
    ("v in y", "y[][]", "v"),
    ("v in [y[0], y[1]]", "y[][]", "v"),
    ("v + 1 in y", "y[][]", "aux_gb[0]"),
])
def test_xcsp3_member_of_an_expression_or_of_a_two_dimensional_list(run, constraint, scope, value):
    # with four variables, an element without index on the variables of the list (#287)
    r = run(f"x = VarArray(size=4, dom=range(2))\ny = VarArray(size=[2, 2], dom=range(2))\nv = Var(dom=range(3))\nsatisfy({constraint})")
    assert r.ok, r.report()
    element = r.xml.find("constraints/element")
    assert element.find("list").text.strip() == scope and element.find("value").text.strip() == value, r.report()


@pytest.mark.parametrize("constraint", ["x[i] in x[1:]", "x[i] not in x[1:]", "Sum(x[:2]) in x[2:]", "x[:2] * [1, 2] in x[2:]", "Maximum(x[:2]) in x[2:]",
                                        "(Sum(x[:2]) in x[2:]) | (i == 0)", "(Sum(x[:2]) not in x[2:]) | (i == 0)", "(Maximum(x[:2]) in [x[2], 3]) | (i == 0)",
                                        "belong(Sum(x[:2]), x[2:])", "not_belong(Sum(x[:2]), x[2:])"])
def test_element_member_of_a_component(run, constraint):
    # the values of the condition of a component (element, sum, ...) must be integers (#249), as with a list written literally (#287),
    # also in a logical expression and with belong() (#288)
    r = run(f"x = VarArray(size=4, dom=range(2))\ni = Var(dom=range(4))\nsatisfy({constraint})")
    assert not r.ok and "must be integers" in r.stdout, r.report()


@pytest.mark.parametrize("constraint, predicate", [
    ("(v in x) | (v == 0)", lambda *t: t[4] in t[:4] or t[4] == 0),
    ("(v in x[:3]) | (v == 0)", lambda *t: t[4] in t[:3] or t[4] == 0),
    ("(v in x[:1]) | (v == 0)", lambda *t: t[4] == t[0] or t[4] == 0),
    ("(v not in x) | (x[0] == 1)", lambda *t: t[4] not in t[:4] or t[0] == 1),
    ("(v not in x[:1]) | (x[1] == 1)", lambda *t: t[4] != t[0] or t[1] == 1),
    ("(v in x) & (v != 0)", lambda *t: t[4] in t[:4] and t[4] != 0),
    ("(v + 1 in x) | (v == 2)", lambda *t: t[4] + 1 in t[:4] or t[4] == 2),
    ("(v in [x[0], x[1], 2]) | (v == 0)", lambda *t: t[4] in (t[0], t[1], 2) or t[4] == 0),
    ("(v in [x[:2], x[2:]]) | (v == 0)", lambda *t: t[4] in t[:4] or t[4] == 0),
    ("(x[0] in x[1:]) | (v == 0)", lambda *t: t[0] in t[1:4] or t[4] == 0),
    ("imply(v == 2, belong(v, x))", lambda *t: t[4] != 2 or t[4] in t[:4]),
    ("imply(v == 0, not_belong(v, x))", lambda *t: t[4] != 0 or t[4] not in t[:4]),
    ("iff(belong(v, x), v == 1)", lambda *t: (t[4] in t[:4]) == (t[4] == 1)),
])
def test_element_member_in_logical_expressions(run, solver, request, constraint, predicate):
    # in a logical expression (and with belong()), member is the intension in(v,set(...)), whatever the number of variables (#288)
    if ("|" in constraint or "imply" in constraint) and "not" not in constraint and "x[:1]" not in constraint:
        bug_for(request, "COSOCO", COSOCO_IN_SET)
    check(run, solver, f"x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\nsatisfy({constraint})", [range(2)] * 4 + [range(3)], predicate)


@pytest.mark.parametrize("constraint, expected", [
    ("(v in x) | (v == 0)", "or(eq(v,0),in(v,set(x[0],x[1],x[2],x[3])))"),
    ("(v not in x) | (v == 0)", "or(eq(v,0),notin(v,set(x[0],x[1],x[2],x[3])))"),
    ("(v in x[:1]) | (v == 0)", "or(eq(v,0),eq(v,x[0]))"),
    ("(v not in x[:1]) | (v == 0)", "or(eq(v,0),ne(v,x[0]))"),
    ("(v in y) | (v == 0)", "or(eq(v,0),in(v,set(y[0],y[2])))"),
    ("(v in [x[1], 2, x[0]]) | (v == 0)", "or(eq(v,0),in(v,set(2,x[0],x[1])))"),
    ("belong(v, x)", "in(v,set(x[0],x[1],x[2],x[3]))"),
    ("not_belong(v, [x[0], 2])", "notin(v,set(2,x[0]))"),
])
def test_xcsp3_member_in_logical_expressions(run, constraint, expected):
    # the hole y[1] is discarded; a single variable gives eq or ne (#288)
    r = run(f"x = VarArray(size=4, dom=range(2))\ny = VarArray(size=3, dom=lambda i: None if i == 1 else range(2))\nv = Var(dom=range(3))\n"
            f"satisfy({constraint})")
    assert r.ok, r.report()
    assert "".join(r.xml.find("constraints/intension").text.split()) == expected, r.report()


# a component (element, sum, maximum) in the scope of a table, replaced by an auxiliary variable as an expression (#285)
# (in the predicates: t[0..2] for x, t[3] for i, t[4] for v)
XIV = "x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(3))\nv = Var(dom=range(4))\n"
DXIV = [range(3)] * 4 + [range(4)]


@pytest.mark.parametrize("table, positive", [("in {(1, 2), (2, 3)}", True), ("in [(1, 2), (2, 3)]", True), ("not in {(1, 2), (2, 3)}", False)])
@pytest.mark.parametrize("term, value", [("x[i]", lambda t: t[t[3]]), ("Sum(x[:2])", lambda t: t[0] + t[1]),
                                         ("Maximum(x[:2])", lambda t: max(t[:2]))])
def test_element_in_a_table(run, solver, term, value, table, positive):
    check(run, solver, XIV + f"satisfy(({term}, v) {table})", DXIV, lambda *t: ((value(t), t[4]) in ((1, 2), (2, 3))) == positive)


def test_element_and_expression_in_a_table(run, solver):
    check(run, solver, XIV + "satisfy((x[i], x[0] + 1, v) in {(1, 2, 2), (2, 1, 3)})", DXIV,
          lambda *t: (t[t[3]], t[0] + 1, t[4]) in ((1, 2, 2), (2, 1, 3)))


def test_xcsp3_element_in_a_table(run):
    r = run(XIV + "satisfy((x[i], v) in {(1, 2), (2, 3)})")
    assert r.ok, r.report()
    assert r.xml.find("constraints/extension/list").text.split() == ["aux_gb[0]", "v"], r.report()
    assert r.xml.find("constraints/element") is not None, r.report()


# arrays with holes (None): x[1] is a hole of x, and m[0][1] is a hole of m
HOLES_1D = "x = VarArray(size=3, dom=lambda a: None if a == 1 else range(3))\n"
HOLES_2D = "m = VarArray(size=[2, 2], dom=lambda a, b: None if b > a else range(2))\nj = Var(dom=range(2))\nk = Var(dom=range(2))\n"


@pytest.mark.parametrize("code", [
    HOLES_1D + "j = Var(dom={0, 2})\nsatisfy(x[j] == 2)",
    HOLES_1D + "j = Var(dom=range(2))\nsatisfy(x[j] == 2)",
    HOLES_1D + "j = Var(dom=range(3))\nsatisfy(x[j] == 2)",
    HOLES_1D + "j = Var(dom=range(3))\nsatisfy((x[j] == 2) | (j == 1))",
    HOLES_2D + "satisfy(m[j][k] == 1)",
    HOLES_2D + "satisfy(m[j, k] == 1)",
    HOLES_2D + "satisfy(m[j][1] == 1)",
    HOLES_2D + "satisfy(m[0][k] == 1)",
])
def test_element_on_an_array_with_holes(run, code):
    # an array with holes cannot be indexed by a variable: the index of a variable in the list without the holes is not its index in the array
    r = run(code)
    assert not r.ok and "has holes (None)" in r.stdout, r.report()


@pytest.mark.parametrize("code, domains, predicate", [
    (HOLES_1D + "j = Var(dom=range(2))\nsatisfy(x[::2][j] == 2)", [range(3)] * 2 + [range(2)], lambda x0, x2, j: (x0, x2)[j] == 2),
    (HOLES_2D + "satisfy(m[j][0] == 1)", [range(2)] * 5, lambda m00, m10, m11, j, k: (m00, m10)[j] == 1),
    (HOLES_2D + "satisfy(m[1][k] == 1)", [range(2)] * 5, lambda m00, m10, m11, j, k: (m10, m11)[k] == 1),
])
def test_element_on_a_part_without_holes_of_an_array_with_holes(run, solver, code, domains, predicate):
    check(run, solver, code, domains, predicate)


# the lists and the matrices, with an index (variable or expression) that can take a value outside the indexes
WARNING_OUTSIDE = "of an element can take values outside the indexes"
X3 = "x = VarArray(size=3, dom=range(3))\n"
M23 = "m = VarArray(size=[2, 3], dom=range(2))\n"
M22 = "m = VarArray(size=[2, 2], dom=range(2))\n"
T23 = "t = cp_array([[1, 2, 0], [1, 2, 0]])\nj = Var(dom=range(3))\nk = Var(dom=range(3))\nv = Var(dom=range(3))\n"


@pytest.mark.parametrize("code", [
    X3 + "i = Var(dom=range(4))\nsatisfy(x[i] == 2)",
    X3 + "i = Var(dom={-1, 2})\nsatisfy(x[i] == 2)",
    X3 + "j = Var(dom=range(3))\nsatisfy(x[j + 1] == 2)",
    X3 + "j = Var(dom=range(3))\nsatisfy(x[j - 1] == 2)",
    X3 + "j = Var(dom=range(3))\nsatisfy(x[abs(j - 3)] == 2)",
    "x = VarArray(size=3, dom=range(4))\nsatisfy(x[x[0]] == 2)",
    "t = cp_array([3, 0, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(t[i] == v)",
    "c = cp_array([2, 2, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(c[i] == v)",
    M23 + "j = Var(dom=range(3))\nk = Var(dom=range(3))\nsatisfy(m[j][k] == 1)",
    M23 + "j = Var(dom=range(2))\nk = Var(dom=range(4))\nsatisfy(m[j][k] == 1)",
    M23 + "j = Var(dom=range(2))\nk = Var(dom=range(3))\nsatisfy(m[j + 1][k] == 1)",
    M23 + "j = Var(dom=range(2))\nk = Var(dom=range(3))\nsatisfy(m[j + 1, k] == 1)",
    M23 + "j = Var(dom=range(2))\nk = Var(dom=range(3))\nsatisfy(m[j][k + 1] == 1)",
    M23 + "j = Var(dom=range(2))\nk = Var(dom=range(3))\nsatisfy(m[j, k + 1] == 1)",
    T23 + "satisfy(t[j][k] == v)",
    T23 + "satisfy(t[j, k] == v)",
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list(run, code, args):
    # an index that can take a value outside the indexes of the list is restricted to the list, with a warning unless -force_element_index is given
    r = run(code, args=args)
    assert r.ok and (WARNING_OUTSIDE in r.stdout) == (len(args) == 0), r.report()


@pytest.mark.parametrize("code, domains, predicate", [
    (X3 + "i = Var(dom=range(5))\nsatisfy(x[i] == 2)", [range(3)] * 3 + [range(5)], lambda *t: t[3] < 3 and t[t[3]] == 2),
    (X3 + "i = Var(dom={-1, 2})\nsatisfy(x[i] == 2)", [range(3)] * 3 + [[-1, 2]], lambda *t: t[3] == 2 and t[2] == 2),
    (X3 + "j = Var(dom=range(3))\nsatisfy(x[j + 1] == 2)", [range(3)] * 4, lambda *t: t[3] < 2 and t[t[3] + 1] == 2),
    (X3 + "j = Var(dom=range(3))\nsatisfy(x[j - 1] == 2)", [range(3)] * 4, lambda *t: t[3] > 0 and t[t[3] - 1] == 2),
    ("t = cp_array([3, 0, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(t[i] == v)", [range(4)] * 2, lambda i, v: i < 3 and (3, 0, 2)[i] == v),
    ("c = cp_array([2, 2, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(c[i] == v)", [range(4)] * 2, lambda i, v: i < 3 and v == 2),
    (M22 + "j = Var(dom=range(3))\nk = Var(dom=range(2))\nsatisfy(m[j][k] == 1)", [range(2)] * 4 + [range(3), range(2)],
     lambda *t: t[4] < 2 and t[2 * t[4] + t[5]] == 1),
    (M22 + "j = Var(dom=range(2))\nk = Var(dom=range(2))\nsatisfy(m[j + 1][k] == 1)", [range(2)] * 6, lambda *t: t[4] < 1 and t[2 * (t[4] + 1) + t[5]] == 1),
    (M22 + "j = Var(dom=range(2))\nk = Var(dom=range(2))\nsatisfy(m[j][k + 1] == 1)", [range(2)] * 6, lambda *t: t[5] < 1 and t[2 * t[4] + t[5] + 1] == 1),
    (M22 + "j = Var(dom=range(2))\nk = Var(dom=range(2))\nsatisfy(m[j, k + 1] == 1)", [range(2)] * 6, lambda *t: t[5] < 1 and t[2 * t[4] + t[5] + 1] == 1),
    ("t = cp_array([[1, 2], [1, 2]])\nj = Var(dom=range(3))\nk = Var(dom=range(2))\nv = Var(dom=range(3))\nsatisfy(t[j][k] == v)",
     [range(3), range(2), range(3)], lambda j, k, v: j < 2 and (1, 2)[k] == v),
    ("t = cp_array([[1, 2], [1, 2]])\nj = Var(dom=range(3))\nk = Var(dom=range(2))\nv = Var(dom=range(3))\nsatisfy(t[j, k] == v)",
     [range(3), range(2), range(3)], lambda j, k, v: j < 2 and (1, 2)[k] == v),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_restricted(run, solver, code, domains, predicate, args):
    # the index cannot take a value outside the indexes of the list, with or without -force_element_index
    check(run, solver, code, domains, predicate, args=args)


# a list of identical integers c and an index i that can take the value 3, outside the list (in the predicates: t[0] for i, t[1] for v, t[2:] for x)
C3_OUTSIDE = "c = cp_array([2, 2, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(5))\nx = VarArray(size=3, dom=range(3))\n"
DC_OUTSIDE = [range(4), range(5)] + [range(3)] * 3
# a matrix of identical integers m and a matrix of identical rows t, with an index j of rows that can take the value 2, outside the matrix
M_OUTSIDE = "m = cp_array([[2, 2, 2], [2, 2, 2]])\nt = cp_array([[1, 2, 3], [1, 2, 3]])\nj = Var(dom=range(3))\nk = Var(dom=range(3))\nv = Var(dom=range(5))\n"
DM_OUTSIDE = [range(3), range(3), range(5)]


@pytest.mark.parametrize("code", [
    pytest.param(C3_OUTSIDE + f"satisfy({constraint})", id=constraint) for constraint in [
        "c[i] == 2", "c[i] == 3", "c[i] != 2", "c[i] < 3", "c[i] in {1, 2}", "c[i] not in {1, 2}", "c[i] + v == 5",
        "(c[i] == v) | (v == 0)", "(c[i] == 2) | (v == 1)", "(c[i] == 3) | (v == 1)", "~(c[i] == 2)", "If(v == 1, Then=c[i] == 3)",
        "x[c[i]] == 1", "c[i] in x", "v in [c[i], 4]", "AllDifferent(c[i], v)", "Count(x, value=c[i]) == 1", "Sum([c[i], v]) == 4", "Sum(x) == c[i]"]
] + [
    pytest.param(C3_OUTSIDE + f"satisfy(v != 0)\n{objective}", id=objective) for objective in ["minimize(c[i])", "minimize(c[i] + v)"]
] + [
    pytest.param(M_OUTSIDE + f"satisfy({constraint})", id=constraint) for constraint in [
        "m[j][k] == v", "m[j][k] == 2", "m[j, k] == 3", "t[j][k] == v", "t[j][k] == 1", "t[j, k] != 2"]
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_identical_integers_with_an_index_outside_the_list(run, code, args):
    # as for any list, the index is restricted to the list, with a warning unless -force_element_index is given (minimize(c[i]) has nothing
    # to optimize, the objective being the constant 2, as when the index is inside the list)
    r = run(code, args=args)
    assert (r.ok or "there is nothing to optimize" in r.stdout) and (WARNING_OUTSIDE in r.stdout) == (len(args) == 0), r.report()


@pytest.mark.parametrize("constraint, predicate", [
    ("c[i] == v", lambda *t: t[1] == 2),
    ("c[i] == 2", lambda *t: True),
    ("c[i] == 3", lambda *t: False),
    ("c[i] != 2", lambda *t: False),
    ("c[i] < 3", lambda *t: True),
    ("c[i] in {1, 2}", lambda *t: True),
    ("c[i] not in {1, 2}", lambda *t: False),
    ("c[i] + v == 5", lambda *t: t[1] == 3),
    ("x[c[i]] == 1", lambda *t: t[4] == 1),
    ("c[i] in x", lambda *t: 2 in t[2:]),
    ("v in [c[i], 4]", lambda *t: t[1] in (2, 4)),
    ("AllDifferent(c[i], v)", lambda *t: t[1] != 2),
    ("Count(x, value=c[i]) == 1", lambda *t: t[2:].count(2) == 1),
    ("Sum([c[i], v]) == 4", lambda *t: t[1] == 2),
    ("Sum(x) == c[i]", lambda *t: sum(t[2:]) == 2),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_identical_integers_with_an_index_outside_the_list_restricted(run, solver, request, constraint, predicate, args):
    # the index i cannot take the value 3, outside the list, with or without -force_element_index
    check_with_v(run, solver, request, C3_OUTSIDE, constraint, DC_OUTSIDE, lambda *t: t[0] < 3 and predicate(*t), 1, args, empty_supports=False)


@pytest.mark.parametrize("constraint, predicate", [
    ("m[j][k] == v", lambda *t: t[2] == 2),
    ("m[j][k] == 2", lambda *t: True),
    ("m[j, k] == 3", lambda *t: False),
    ("t[j][k] == v", lambda *t: t[2] == t[1] + 1),
    ("t[j][k] == 1", lambda *t: t[1] == 0),
    ("t[j, k] != 2", lambda *t: t[1] != 1),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_a_matrix_of_identical_integers_with_an_index_outside_the_matrix_restricted(run, solver, request, constraint, predicate, args):
    # the index j cannot take the value 2, outside the matrix, with or without -force_element_index
    check_with_v(run, solver, request, M_OUTSIDE, constraint, DM_OUTSIDE, lambda *t: t[0] < 2 and predicate(*t), 2, args, empty_supports=False)


# an index i that can take the value 3, outside the lists x (variables), t (integers) and c (identical integers), in logical expressions
# (in the predicates: t[0] for i, t[1] for v, t[2:] for x)
LOGICAL = ("i = Var(dom=range(4))\nv = Var(dom=range(5))\nx = VarArray(size=3, dom=range(3))\nt = cp_array([3, 0, 2])\nc = cp_array([2, 2, 2])\n")
DL = [range(4), range(5)] + [range(3)] * 3


def x_eq(t, k):  # x[i] == k, false when i is outside the list
    return t[0] < 3 and t[2 + t[0]] == k


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[i] == 2) | (v == 1)", lambda *t: x_eq(t, 2) or t[1] == 1),
    ("~(x[i] == 2)", lambda *t: not x_eq(t, 2)),
    ("If(v == 1, Then=x[i] == 2)", lambda *t: t[1] != 1 or x_eq(t, 2)),
    ("If(x[i] == 2, Then=v == 1)", lambda *t: not x_eq(t, 2) or t[1] == 1),
    ("If(i < 3, Then=x[i] == 2)", lambda *t: t[0] >= 3 or x_eq(t, 2)),  # the index is checked by the model
    ("iff(x[i] == 2, v == 1)", lambda *t: x_eq(t, 2) == (t[1] == 1)),
    ("xor(x[i] == 2, v == 1)", lambda *t: x_eq(t, 2) != (t[1] == 1)),
    ("((x[i] == 2) & (v == 1)) | (v == 0)", lambda *t: (x_eq(t, 2) and t[1] == 1) or t[1] == 0),
    ("both(x[i] == 2, v == 1)", lambda *t: x_eq(t, 2) and t[1] == 1),  # a conjunction posted directly restricts the index
    ("(x[i] + v == 3) | (v == 0)", lambda *t: (t[0] < 3 and t[2 + t[0]] + t[1] == 3) or t[1] == 0),
    ("(x[i] in {1, 2}) | (v == 0)", lambda *t: (t[0] < 3 and t[2 + t[0]] in (1, 2)) or t[1] == 0),
    ("(x[x[i]] == 1) | (v == 0)", lambda *t: (t[0] < 3 and t[2 + t[2 + t[0]]] == 1) or t[1] == 0),
    ("(t[i] == v) | (v == 0)", lambda *t: (t[0] < 3 and (3, 0, 2)[t[0]] == t[1]) or t[1] == 0),
    ("~(t[i] == 2)", lambda *t: not (t[0] < 3 and (3, 0, 2)[t[0]] == 2)),
    ("(c[i] == 2) | (v == 1)", lambda *t: t[0] < 3 or t[1] == 1),
    ("(c[i] == v) | (v == 0)", lambda *t: (t[0] < 3 and t[1] == 2) or t[1] == 0),
    ("~(c[i] == 2)", lambda *t: t[0] >= 3),
    ("If(v == 1, Then=c[i] == 3)", lambda *t: t[1] != 1),
    ("If(c[i] == 2, Then=v == 1)", lambda *t: t[0] >= 3 or t[1] == 1),
    ("If(i < 3, Then=c[i] == v)", lambda *t: t[0] >= 3 or t[1] == 2),  # as in the model LinearToProgram
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_in_logical_expressions(run, solver, constraint, predicate, args):
    # in a logical expression, an element whose index is outside the list does not hold, and its index is not restricted for the whole model
    check(run, solver, LOGICAL + f"satisfy({constraint})", DL, predicate, args=args)


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[k + 1] == 2) | (v == 0)", lambda k, v, *x: (k + 1 < 3 and x[k + 1] == 2) or v == 0),
    ("~(x[k + 1] == 2)", lambda k, v, *x: not (k + 1 < 3 and x[k + 1] == 2)),
    ("(c[k + 1] == v) | (v == 0)", lambda k, v, *x: (k + 1 < 3 and v == 2) or v == 0),
    ("~(c[k + 1] == 2)", lambda k, v, *x: k + 1 >= 3),
])
def test_element_with_an_expression_as_index_outside_the_list_in_logical_expressions(run, solver, constraint, predicate):
    # the expression k + 1 can take the value 3, outside the lists x (variables) and c (identical integers)
    code = "k = Var(dom=range(3))\nv = Var(dom=range(3))\nx = VarArray(size=3, dom=range(3))\nc = cp_array([2, 2, 2])\n"
    check(run, solver, code + f"satisfy({constraint})", [range(3)] * 5, predicate)


def test_element_with_an_index_outside_the_list_as_objective(run, solver):
    # an objective restricts the index of its elements to the list (t[0] for i, t[1] for v, t[2:] for x)
    r = run(LOGICAL + "satisfy(v != 0)\nminimize(x[i] + v)", solver=solver)
    assert_optimum(r, brute_force(DL, lambda *t: t[0] < 3 and t[1] != 0), lambda *t: t[2 + t[0]] + t[1])


# a matrix m of variables, a matrix t of identical rows and a matrix n of identical integers, with indexes j and k that can take the value 2,
# outside the rows of the matrices (in the predicates: t[:6] for m, t[6] for j, t[7] for k, t[8] for v)
LOGICAL_M = ("m = VarArray(size=[2, 3], dom=range(2))\nj = Var(dom=range(3))\nk = Var(dom=range(3))\nv = Var(dom=range(2))\n"
             "t = cp_array([[1, 2, 3], [1, 2, 3]])\nn = cp_array([[2, 2, 2], [2, 2, 2]])\n")
DLM = [range(2)] * 6 + [range(3), range(3), range(2)]


def m_eq(t, k, d=0):  # m[j][k + d] == k, false when an index is outside the matrix
    return t[6] < 2 and t[7] + d < 3 and t[3 * t[6] + t[7] + d] == k


@pytest.mark.parametrize("constraint, predicate", [
    ("(m[j][k] == 1) | (v == 0)", lambda *t: m_eq(t, 1) or t[8] == 0),
    ("~(m[j, k] == 1)", lambda *t: not m_eq(t, 1)),
    ("(m[j][k + 1] == 1) | (v == 0)", lambda *t: m_eq(t, 1, 1) or t[8] == 0),
    ("~(m[j, k + 1] == 1)", lambda *t: not m_eq(t, 1, 1)),
    ("(t[j][k] == v) | (v == 0)", lambda *t: (t[6] < 2 and t[7] + 1 == t[8]) or t[8] == 0),
    ("~(t[j, k] == 2)", lambda *t: not (t[6] < 2 and t[7] == 1)),
    ("(n[j][k] == 2) | (v == 1)", lambda *t: t[6] < 2 or t[8] == 1),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_a_matrix_with_an_index_outside_the_matrix_in_logical_expressions(run, solver, request, constraint, predicate, args):
    # in a logical expression, an element whose row index is outside the matrix does not hold (its value being an auxiliary variable)
    if constraint.startswith(("(m[", "~(m[")):
        bug_for(request, "CHOCO", CHOCO_MATRIX)
    check(run, solver, LOGICAL_M + f"satisfy({constraint})", DLM, predicate, args=args)


@pytest.mark.parametrize("constraint, predicate", [
    ("b == conjunction(x[i] == 2, i != 1)", lambda i, b, *x: b == (i < 3 and x[i] == 2 and i != 1)),
    ("b == ((x[i] == 2) & (i != 1))", lambda i, b, *x: b == (i < 3 and x[i] == 2 and i != 1)),
    ("b == disjunction(x[i] == 2, i == 1)", lambda i, b, *x: b == ((i < 3 and x[i] == 2) or i == 1)),
    ("b != conjunction(x[i] == 2, i != 1)", lambda i, b, *x: b != (i < 3 and x[i] == 2 and i != 1)),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_in_reified_expressions(run, solver, constraint, predicate, args):
    # a 0/1 variable compared with a Boolean expression is a logical expression: an element whose index is outside the list does not hold
    # (t[0] for i, t[1] for b, t[2:] for x)
    code = "i = Var(dom=range(4))\nb = Var(dom={0, 1})\nx = VarArray(size=3, dom=range(3))\n"
    check(run, solver, code + f"satisfy({constraint})", [range(4), range(2)] + [range(3)] * 3, predicate, args=args)


# indexes i[j] that can take the value 2, outside the list x, in the Boolean terms x[i[j]] == 2 of a count or of a sum
# (in the predicates: t[:2] for x, t[2:5] for i, t[5] for y)
BOOLEAN_TERMS = "x = VarArray(size=2, dom=range(3))\ni = VarArray(size=3, dom=range(3))\ny = Var(dom=range(2))\n"
DB = [range(3)] * 5 + [range(2)]
TERMS = "x[i[j]] == 2 for j in range(3)"


def holding(t, n=3):  # the number of terms x[i[j]] == 2 that hold, a term being false when its index is outside the list
    return sum(1 for j in range(n) if t[2 + j] < 2 and t[t[2 + j]] == 2)


# the Boolean terms guarded on their own (#284): the embedded CHOCO gives some solutions several times
OWN_CASES = [
    (f"Exist({TERMS})", lambda *t: holding(t) >= 1),
    (f"AtLeastOne({TERMS})", lambda *t: holding(t) >= 1),
    (f"AnyHold({TERMS})", lambda *t: holding(t) >= 1),
    (f"NotExist({TERMS})", lambda *t: holding(t) == 0),
    (f"NoneHold({TERMS})", lambda *t: holding(t) == 0),
    (f"ExactlyOne({TERMS})", lambda *t: holding(t) == 1),
    (f"AtMostOne({TERMS})", lambda *t: holding(t) <= 1),
    (f"Count([{TERMS}], value=1) >= 2", lambda *t: holding(t) >= 2),
    (f"Sum({TERMS}) >= 1", lambda *t: holding(t) >= 1),
    (f"Sum({TERMS}) <= 1", lambda *t: holding(t) <= 1),
    ("Sum(x[i[j]] == 2 for j in range(2)) >= 1", lambda *t: holding(t, 2) >= 1),
    (f"Exist({TERMS}) | (y == 1)", lambda *t: holding(t) >= 1 or t[5] == 1),
    (f"If(y == 1, Then=Exist({TERMS}))", lambda *t: t[5] == 0 or holding(t) >= 1),
    (f"If(y == 1, Then=Sum({TERMS}) >= 1)", lambda *t: t[5] == 0 or holding(t) >= 1),
]
OWN_CONSTRAINTS = {constraint for constraint, _ in OWN_CASES}


@pytest.mark.parametrize("constraint, predicate", OWN_CASES + [
    (f"AllHold({TERMS})", lambda *t: holding(t) == 3),  # a conjunction posted directly restricts the indexes
    (f"disjunction({TERMS})", lambda *t: holding(t) >= 1),
    # integer terms: the smallest Boolean expression containing the elements is the whole count, which restricts the indexes when posted directly
    ("Count([x[i[j]] for j in range(3)], value=2) >= 1", lambda *t: all(t[2 + j] < 2 for j in range(3)) and holding(t) >= 1),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_in_boolean_terms(run, solver, constraint, predicate, args):
    # as in MiniZinc, each Boolean term of a count or of a sum is its own Boolean context: an element whose index is outside the list only makes
    # its own term false
    if solver == "CHOCO" and constraint in OWN_CONSTRAINTS:
        pytest.skip(CHOCO_DUPLICATES)
    check(run, solver, BOOLEAN_TERMS + f"satisfy({constraint})", DB, predicate, args=args)


WEIGHTED = "x = VarArray(size=2, dom=range(3))\ni = VarArray(size=3, dom=range(2))\ny = Var(dom=range(2))\n"
DW = [range(3)] * 2 + [range(2)] * 4


def held(t, j, v=2):  # the 0/1 value of x[i[j]] == v, false when the index is outside the list
    return int(t[2 + j] < 2 and t[t[2 + j]] == v)


def weighted(t):  # the sum of the terms x[i[j]] == 2 weighted by j + 1
    return sum(held(t, j) * (j + 1) for j in range(3))


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[i[0]] == 2) + (x[i[1]] == 2) >= 1", lambda *t: held(t, 0) + held(t, 1) >= 1),
    ("Sum((x[i[j]] == 2) * (j + 1) for j in range(3)) >= 3", lambda *t: weighted(t) >= 3),
    ("Sum((x[i[j]] == 2) * y for j in range(3)) >= 1", lambda *t: sum(held(t, j) for j in range(3)) * t[5] >= 1),
    ("Sum([x[i[j]] == 2 for j in range(3)] * cp_array([1, 2, 3])) >= 3", lambda *t: weighted(t) >= 3),
    ("Sum(cp_array(x[i[j]] == 2 for j in range(3)) * [1, 2, 3]) >= 3", lambda *t: weighted(t) >= 3),
    ("Sum(cp_array([1, 2, 3]) * [x[i[j]] == 2 for j in range(3)]) >= 3", lambda *t: weighted(t) >= 3),
    ("[x[i[j]] == 2 for j in range(3)] * [1, 2, 3] >= 3", lambda *t: weighted(t) >= 3),
    ("Sum([x[0] == 2, x[i[1]] == 2, x[i[2]] == 1] * [1, 2, 3]) >= 3", lambda *t: int(t[0] == 2) + 2 * held(t, 1) + 3 * held(t, 2, 1) >= 3),
    ("sum(x[i[j]] == 2 for j in range(3)) == 2", lambda *t: sum(held(t, j) for j in range(3)) == 2),
    ("y * (x[i[0]] == 2) + (x[i[1]] == 1) * y == 1", lambda *t: t[5] * held(t, 0) + held(t, 1, 1) * t[5] == 1),
    ("2 * (x[i[0]] == 2) + 3 * (x[i[1]] == 1) == 2", lambda *t: 2 * held(t, 0) + 3 * held(t, 1, 1) == 2),
    ("-(x[i[0]] == 2) + 1 - (x[i[1]] == 1) == 0", lambda *t: -held(t, 0) + 1 - held(t, 1, 1) == 0),
    ("1 - (x[i[0]] == 2) == y", lambda *t: 1 - held(t, 0) == t[5]),
    ("(x[i[0]] == 2) - (x[i[1]] == 2) == 0", lambda *t: held(t, 0) == held(t, 1)),
    ("(x[i[0]] == 2) * x[i[1]] >= 1", lambda *t: held(t, 0) * t[t[3]] >= 1),
    ("(x[i[0]] == y) + (x[i[1]] != 1) == 1", lambda *t: int(t[t[2]] == t[5]) + int(t[t[3]] != 1) == 1),
    # other constraints than element, as operands
    ("(Sum(x) > 2) + (x[i[0]] == 1) == 1", lambda *t: int(t[0] + t[1] > 2) + held(t, 0, 1) == 1),
    ("AllDifferent(x) + (x[i[0]] == 1) == 1", lambda *t: int(t[0] != t[1]) + held(t, 0, 1) == 1),
])
def test_element_compared_with_a_value_as_operand_of_an_arithmetic_operator(run, solver, constraint, predicate):
    # an element compared with a value (as x[i[0]] == 2) is a constraint, which is its 0/1 value when it is an operand of an arithmetic operator or
    # a term of a scalar product, as for any Boolean expression (bool2int in MiniZinc) (#304)
    check(run, solver, WEIGHTED + f"satisfy({constraint})", DW, predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[i[0]] == 2) + (x[i[1]] == 2) >= 1", lambda *t: held(t, 0) + held(t, 1) >= 1),
    ("Sum((x[i[j]] == 2) * (j + 1) for j in range(3)) >= 3", lambda *t: weighted(t) >= 3),
    ("Sum((x[i[j]] == 2) * y for j in range(3)) >= 1", lambda *t: sum(held(t, j) for j in range(3)) * t[5] >= 1),
    ("Sum(cp_array(x[i[j]] == 2 for j in range(3)) * [1, 2, 3]) >= 3", lambda *t: weighted(t) >= 3),
    ("[x[i[j]] == 2 for j in range(3)] * [1, 2, 3] >= 3", lambda *t: weighted(t) >= 3),
    ("1 - (x[i[0]] == 2) == y", lambda *t: 1 - held(t, 0) == t[5]),
    ("(x[i[0]] == 2) - (x[i[1]] == 2) == 0", lambda *t: held(t, 0) == held(t, 1)),
    # the integer x[i[1]] is not in a Boolean expression: the whole constraint, posted directly, restricts its index to the list
    ("(x[i[0]] == 2) * x[i[1]] >= 1", lambda *t: t[3] < 2 and held(t, 0) * t[t[3]] >= 1),
])
def test_element_compared_with_a_value_as_operand_of_an_arithmetic_operator_with_an_index_outside_the_list(run, solver, constraint, predicate):
    # as in MiniZinc, the 0/1 value of an element compared with a value is its own Boolean context: it is 0 when the index is outside the list
    # (#284)
    if solver == "CHOCO" and ("Sum(" in constraint or "* [" in constraint):  # posted as a sum of these terms
        pytest.skip(CHOCO_DUPLICATES)
    check(run, solver, BOOLEAN_TERMS + f"satisfy({constraint})", DB, predicate)


@pytest.mark.parametrize("code, predicate", [
    ("satisfy(Sum((x[i[j]] + 1 == 3) * (j + 1) for j in range(3)) >= 3)", lambda *t: weighted(t) >= 3),
    ("satisfy((x[i[0]] + 1 == 3) + (x[i[1]] == 2) >= 1)", lambda *t: held(t, 0) + held(t, 1) >= 1),
    ("satisfy([x[i[j]] + 1 == 3 for j in range(3)] * [1, 2, 3] >= 3)", lambda *t: weighted(t) >= 3),
    ("satisfy(1 - (x[i[0]] + 1 == 3) == y)", lambda *t: 1 - held(t, 0) == t[5]),
    # an expression posted directly restricts its index to the list, even when it is also used in another expression
    ("p = x[i[0]] + 1 == 3\nsatisfy(p, p * 2 + (x[i[1]] == 2) >= 1)", lambda *t: held(t, 0) == 1),
    ("p = x[i[0]] + 1 == 3\nsatisfy(p, Sum([p, x[i[1]] + 1 == 3]) >= 1)", lambda *t: held(t, 0) == 1),
    ("p = x[i[0]] + 1 == 3\nsatisfy(p, ~p | (y == 1))", lambda *t: held(t, 0) == 1 and t[5] == 1),
])
def test_boolean_expression_as_operand_of_an_arithmetic_operator_with_an_index_outside_the_list(run, solver, code, predicate):
    # as in MiniZinc, a Boolean expression that is an operand of an arithmetic operator (or a term of a scalar product) is its own Boolean
    # context: it is false when the index of an element in it is outside the list (#284)
    if solver == "CHOCO" and ("Sum(" in code or "* [" in code):  # posted as a sum of these terms
        pytest.skip(CHOCO_DUPLICATES)
    check(run, solver, BOOLEAN_TERMS + code, DB, predicate)


@pytest.mark.parametrize("header, domains, code, predicate", [
    (WEIGHTED, DW, "p = x[i[0]] == 2\nsatisfy(p, p | (y == 1))", lambda *t: held(t, 0) == 1),
    (WEIGHTED, DW, "q = Sum(x) > 2\nsatisfy(q, q | (y == 0))", lambda *t: t[0] + t[1] > 2),
    (WEIGHTED, DW, "p = x[i[0]] == 2\nsatisfy(p | (y == 1), p | (y == 0))", lambda *t: held(t, 0) == 1),
    (WEIGHTED, DW, "p = x[i[0]] == 2\nsatisfy(p, p + (x[i[1]] == 2) >= 1)", lambda *t: held(t, 0) == 1),
    (WEIGHTED, DW, "p = x[i[0]] == 2\nsatisfy(p, Sum([p, x[i[1]] == 1]) >= 1)", lambda *t: held(t, 0) == 1),
    (WEIGHTED, DW, "p = x[i[0]] == 2\nsatisfy(p, ~p | (y == 1))", lambda *t: held(t, 0) == 1 and t[5] == 1),
    (WEIGHTED, DW, "q = Sum(x) > 2\nsatisfy(q, Exist([q, x[0] == 1]))", lambda *t: t[0] + t[1] > 2),
    # the index can be outside the list
    (BOOLEAN_TERMS, DB, "p = x[i[0]] == 2\nsatisfy(p, p | (y == 1))", lambda *t: held(t, 0) == 1),
    (BOOLEAN_TERMS, DB, "p = x[i[0]] == 2\nsatisfy(p | (y == 1), p | (y == 0))", lambda *t: held(t, 0) == 1),
])
def test_constraint_posted_directly_and_used_in_another_expression(run, solver, header, domains, code, predicate):
    # a constraint (as x[i] == 2, or Sum(x) > 2) used in an expression is replaced there by an expression built from a copy: posted directly,
    # it keeps its condition (#306)
    check(run, solver, header + code, domains, predicate)


# a partial constraint (a sum, an element) stored in a Python variable and used several times (in the predicates: t[:3] for x, t[3] for i, t[4] for y)
REUSED = "x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(3))\ny = Var(dom=range(3))\n"
DR = [range(3)] * 5
# a row of a (square) matrix (in the predicates: t[:9] for M, t[9] for i, t[10] for j)
REUSED_ROW = "M = VarArray(size=[3, 3], dom=range(2))\ni = Var(dom=range(3))\nj = Var(dom=range(3))\nr = M[i]\n"
DRR = [range(2)] * 9 + [range(3)] * 2


@pytest.mark.parametrize("header, domains, code, predicate", [
    (REUSED, DR, "s = Sum(x)\nsatisfy(s >= 1, s <= 3)", lambda *t: 1 <= sum(t[:3]) <= 3),
    (REUSED, DR, "s = Sum(x)\nsatisfy(s in {1, 2}, s != 1)", lambda *t: sum(t[:3]) == 2),
    (REUSED, DR, "s = Sum(x)\nt = s >= 2\nsatisfy(t, s <= 3)", lambda *t: 2 <= sum(t[:3]) <= 3),
    (REUSED, DR, "s = Sum(x)\nsatisfy(-s >= -3, s >= 1)", lambda *t: 1 <= sum(t[:3]) <= 3),
    (REUSED, DR, "s = Sum(x)\nsatisfy(s * 2 >= 3, s <= 3)", lambda *t: 2 <= sum(t[:3]) <= 3),
    (REUSED, DR, "s = Sum(x)\nsatisfy(s + y >= 4, s <= 2)", lambda *t: sum(t[:3]) + t[4] >= 4 and sum(t[:3]) <= 2),
    (REUSED, DR, "s = Sum(x)\nsatisfy(s - y >= 1, s - y <= 1, s <= 2)", lambda *t: sum(t[:3]) - t[4] == 1 and sum(t[:3]) <= 2),
    (REUSED, DR, "e = x[i]\nsatisfy(e >= 1, e <= 1)", lambda *t: t[t[3]] == 1),
    (REUSED, DR, "e = x[i]\nsatisfy(e == 2, e != 0)", lambda *t: t[t[3]] == 2),
    (REUSED_ROW, DRR, "satisfy(r[j] == 1, r[0] == 0)", lambda *t: t[3 * t[9] + t[10]] == 1 and t[3 * t[9]] == 0),
])
def test_partial_constraint_used_several_times(run, solver, header, domains, code, predicate):
    # each comparison (or operation) of a partial constraint builds its own constraint, the partial constraint being unchanged (#307)
    check(run, solver, header + code, domains, predicate)


# an index i that can take the value 3, outside the list x, with an element in an argument written as a string in the XCSP3 file (matrix,
# tuples of NoOverlap, literals of Clause), whose guard must be found too (in the predicates: t[:3] for x, t[3] for i, t[4:] for y)
STRING_ARGS = "x = VarArray(size=3, dom={0, 1})\ni = Var(dom=range(4))\ny = VarArray(size=3, dom={0, 1})\n"
DS = [range(2)] * 3 + [range(4)] + [range(2)] * 3


def x_i(t):  # x[i], i being restricted to the list (the constraint being posted directly)
    return t[t[3]]


@pytest.mark.parametrize("constraint, predicate", [
    ("AllDifferent([[x[i], y[0]], [y[1], y[2]]], matrix=True)", lambda *t: x_i(t) != t[4] and t[5] != t[6] and x_i(t) != t[5] and t[4] != t[6]),
    ("LexIncreasing([[x[i], y[0]], [y[1], y[2]]], matrix=True)", lambda *t: (x_i(t), t[4]) <= (t[5], t[6]) and (x_i(t), t[5]) <= (t[4], t[6])),
    ("Clause([x[i], y[0]], phases=[True, False])", lambda *t: x_i(t) == 1 or t[4] == 0),
    ("NoOverlap(origins=[(x[i], y[0]), (y[1], y[2])], lengths=[(1, 1), (1, 1)])", lambda *t: (x_i(t), t[4]) != (t[5], t[6])),
    ("NoOverlap(origins=[(y[0], y[1]), (y[2], y[1])], lengths=[(x[i], 1), (1, 1)])",
     lambda *t: t[4] + x_i(t) <= t[6] or t[6] + 1 <= t[4]),  # with boxes, zero_ignored is False
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_in_an_argument_written_as_a_string(run, solver, request, constraint, predicate, args):
    # posted directly, the constraint restricts the index of its element to the list, although its argument is written as a string
    if solver == "COSOCO" and constraint.startswith("Clause"):
        pytest.skip(COSOCO_CLAUSE)
    if "matrix=True" in constraint:
        bug_for(request, "COSOCO", COSOCO_ROWS)
    if "lengths=[(x[i], 1)" in constraint:
        pytest.skip(NOOVERLAP_2D_ZERO)
    if constraint.startswith("NoOverlap"):
        bug_for(request, "ACE", ACE_NOOVERLAP_2D)
        bug_for(request, "COSOCO", COSOCO_NOOVERLAP_2D)
    check(run, solver, STRING_ARGS + f"satisfy({constraint})", DS, lambda *t: t[3] < 3 and predicate(*t), args=args)


# an element, a sum, a count or a maximum given as an origin, a length or a height of NoOverlap (one or two dimensions) and Cumulative, replaced
# by an auxiliary variable (#302) (in the predicates: t[:3] for x, t[3] for i, t[4:] for y)
TERMS = "x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(3))\ny = VarArray(size=3, dom=range(3))\n"
DT = [range(3)] * 7


@pytest.mark.parametrize("term, value", [
    ("x[i]", lambda t: t[t[3]]),
    ("Sum(x[0], x[1])", lambda t: t[0] + t[1]),
    ("Count(x, value=1)", lambda t: t[:3].count(1)),
    ("Maximum(x)", lambda t: max(t[:3])),
], ids=["element", "sum", "count", "maximum"])
@pytest.mark.parametrize("constraint, predicate", [
    ("NoOverlap(origins=[T, y[0]], lengths=[1, 1])", lambda v, t: v != t[4]),
    ("NoOverlap(origins=[y[0], y[1]], lengths=[T, 1])", lambda v, t: v == 0 or t[4] + v <= t[5] or t[5] + 1 <= t[4]),
    ("NoOverlap(tasks=[(T, 1), (y[0], 1)])", lambda v, t: v != t[4]),
    ("NoOverlap(origins=[(T, y[0]), (y[1], y[2])], lengths=[(1, 1), (1, 1)])", lambda v, t: (v, t[4]) != (t[5], t[6])),
    ("NoOverlap(origins=[(y[0], y[1]), (y[2], y[1])], lengths=[(T, 1), (1, 1)])",
     lambda v, t: t[4] + v <= t[6] or t[6] + 1 <= t[4]),  # with boxes, zero_ignored is False
    ("Cumulative(origins=[T, y[0]], lengths=[1, 1], heights=[1, 1]) <= 1", lambda v, t: v != t[4]),
    ("Cumulative(origins=[y[0], y[1]], lengths=[T, 1], heights=[1, 1]) <= 1", lambda v, t: v == 0 or t[4] + v <= t[5] or t[5] + 1 <= t[4]),
    ("Cumulative(origins=[y[0], y[1]], lengths=[1, 1], heights=[T, 1]) <= 1", lambda v, t: v == 0 or v <= 1 and t[4] != t[5]),
], ids=["noOverlap-origin", "noOverlap-length", "noOverlap-tasks", "noOverlap-2D-origin", "noOverlap-2D-length", "cumulative-origin",
        "cumulative-length", "cumulative-height"])
def test_element_and_other_components_as_terms_of_no_overlap_and_cumulative(run, solver, request, term, value, constraint, predicate):
    if "lengths=[(T, 1)" in constraint:
        pytest.skip(NOOVERLAP_2D_ZERO)
    if constraint.startswith("NoOverlap(origins=[("):  # two dimensions
        bug_for(request, "ACE", ACE_NOOVERLAP_2D)
        bug_for(request, "COSOCO", COSOCO_NOOVERLAP_2D)
    check(run, solver, TERMS + f"satisfy({constraint.replace('T', term)})", DT, lambda *t: predicate(value(t), t))


# an index i that can take the value 3, outside the list x, with an element in a set, a frozenset, a tuple or a generator given in a list of satisfy()
# (in the predicates: t[:3] for x, t[3] for i, t[4] for y)
NESTED = "x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(4))\ny = Var(dom=range(2))\n"
DN = [range(3)] * 3 + [range(4), range(2)]


def x_i_eq_2(t):  # x[i] == 2, false when i is outside the list
    return t[3] < 3 and t[t[3]] == 2


@pytest.mark.parametrize("constraints, predicate", [
    ("[{x[i] == 2}, y == 0]", lambda *t: x_i_eq_2(t) and t[4] == 0),
    ("[frozenset([x[i] == 2]), y == 0]", lambda *t: x_i_eq_2(t) and t[4] == 0),
    ("[x[0] == 0, (x[i] == 2, y == 0)]", lambda *t: t[0] == 0 and x_i_eq_2(t) and t[4] == 0),
    ("[(x[i] == 2 for _ in range(1)), y == 0]", lambda *t: x_i_eq_2(t) and t[4] == 0),
    ("[{(x[i] == 2) | (y == 1)}, x[0] == 0]", lambda *t: (x_i_eq_2(t) or t[4] == 1) and t[0] == 0),
    ("[frozenset([(x[i] == 2) | (y == 1)]), x[0] == 0]", lambda *t: (x_i_eq_2(t) or t[4] == 1) and t[0] == 0),
    ("[x[0] == 0, ((x[i] == 2) | (y == 1), x[1] == 0)]", lambda *t: t[0] == 0 and (x_i_eq_2(t) or t[4] == 1) and t[1] == 0),
    ("[((x[i] == 2) | (y == 1) for _ in range(1)), x[0] == 0]", lambda *t: (x_i_eq_2(t) or t[4] == 1) and t[0] == 0),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_in_a_nested_structure(run, solver, constraints, predicate, args):
    # a structure nested in a list of satisfy() is handled as a list: posted directly, the element restricts its index; in a logical
    # expression, it does not hold when its index is outside the list
    check(run, solver, NESTED + f"satisfy({constraints})", DN, predicate, args=args)


# an index that can never be an index of the list: a variable i with the values 5 and 6, or the expression j + 5, for a list x of variables and a
# list c of identical integers; the element never holds, with a warning (in the predicates: t[:3] for x, t[3] for i or j, t[4] for y)
NEVER_I = "x = VarArray(size=3, dom=range(3))\ni = Var(dom={5, 6})\ny = Var(dom=range(2))\nc = cp_array([2, 2, 2])\n"
NEVER_J = "x = VarArray(size=3, dom=range(3))\nj = Var(dom=range(3))\ny = Var(dom=range(2))\n"
WARNING_NEVER = "of an element can never be an index of the list"


@pytest.mark.parametrize("code, domain, constraint, predicate", [
    (NEVER_I, [5, 6], "x[i] == 2", lambda *t: False),
    (NEVER_I, [5, 6], "(x[i] == 2) | (y == 1)", lambda *t: t[4] == 1),
    (NEVER_I, [5, 6], "~(x[i] == 2)", lambda *t: True),
    (NEVER_I, [5, 6], "If(y == 1, Then=x[i] == 2)", lambda *t: t[4] != 1),
    (NEVER_I, [5, 6], "c[i] == 2", lambda *t: False),
    (NEVER_I, [5, 6], "(c[i] == 2) | (y == 1)", lambda *t: t[4] == 1),
    (NEVER_J, range(3), "x[j + 5] == 2", lambda *t: False),
    (NEVER_J, range(3), "(x[j + 5] == 2) | (y == 1)", lambda *t: t[4] == 1),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_never_in_the_list(run, solver, request, code, domain, constraint, predicate, args):
    # as in MiniZinc, the element never holds: posted directly, the model is unsatisfiable; the warning is not displayed with -force_element_index
    if constraint == "c[i] == 2":  # always false, posted as a table with an empty set of supports
        bug_for(request, ("ACE", "CHOCO"), EMPTY_SUPPORTS)
    r = check(run, solver, code + f"satisfy({constraint})", [range(3)] * 3 + [domain, range(2)], predicate, args=args)
    assert (WARNING_NEVER in r.stdout) == (len(args) == 0), r.report()


@pytest.mark.parametrize("constraint, predicate", [
    ("r[k] == [v, w]", lambda k, v, w: [v, w] == [[1, 2], [3, 0]][k]),
    ("r[k] == (v, w)", lambda k, v, w: [v, w] == [[1, 2], [3, 0]][k]),
    ("r[k] == (3, w)", lambda k, v, w: [3, w] == [[1, 2], [3, 0]][k]),
    ("q[k] == (v, w)", lambda k, v, w: (v, w) == ((1, 2), (3, 0))[k]),
    ("v in r[k]", lambda k, v, w: v in [[1, 2], [3, 0]][k]),
    ("r[k] == {v, w}", lambda k, v, w: sorted([v, w]) == sorted([[1, 2], [3, 0]][k])),
])
def test_element_on_rows_of_integers(run, solver, constraint, predicate):
    # a list of rows of integers indexed by a variable gives a row, compared with a list (or a tuple, #293, or a set) of variables
    code = "r = cp_array([[1, 2], [3, 0]])\nq = cp_array([(1, 2), (3, 0)])\nk = Var(dom=range(2))\nv = Var(dom=range(4))\nw = Var(dom=range(4))\n"
    check(run, solver, code + f"satisfy({constraint})", [range(2), range(4), range(4)], predicate)


# ------------------------------------------------------------------------------- element on integers compared with integers (#294)

# XCSP3-core requires a variable in the condition of an element whose list contains integers: posted directly, the element is a unary constraint
# on its index; in a larger expression, the element is replaced by an auxiliary variable (aux equal to t[i])
T4 = "t = cp_array([3, 0, 2, 0])\ni = Var(dom=range(4))\ny = Var(dom=range(2))\n"


def t4(i):
    return (3, 0, 2, 0)[i]


@pytest.mark.parametrize("constraint, predicate", [
    ("t[i] == 0", lambda i, y: t4(i) == 0),
    ("t[i] == 3", lambda i, y: t4(i) == 3),
    ("t[i] != 0", lambda i, y: t4(i) != 0),
    ("t[i] < 2", lambda i, y: t4(i) < 2),
    ("t[i] >= 2", lambda i, y: t4(i) >= 2),
    ("t[i] in {0, 2}", lambda i, y: t4(i) in (0, 2)),
    ("t[i] not in {0, 2}", lambda i, y: t4(i) not in (0, 2)),
    ("t[i] in range(1, 3)", lambda i, y: t4(i) in (1, 2)),
    ("t[i].among({0, 3})", lambda i, y: t4(i) in (0, 3)),
    ("t[i].is_not_in({3})", lambda i, y: t4(i) != 3),
    ("(t[i] in {0, 2, 3}) & (y == 1)", lambda i, y: y == 1),
    ("t[i] == 7", lambda i, y: False),
    ("(t[i] < 2) | (y == 1)", lambda i, y: t4(i) < 2 or y == 1),
    ("~(t[i] == 0)", lambda i, y: t4(i) != 0),
    ("If(y == 1, Then=t[i] in {2, 3})", lambda i, y: y == 0 or t4(i) in (2, 3)),
    ("(t[i] == 7) | (y == 1)", lambda i, y: y == 1),
])
def test_element_on_integers_compared_with_integers(run, solver, request, constraint, predicate):
    if constraint == "t[i] == 7":  # the constraint false, posted by a table with an empty set of supports
        bug_for(request, ("ACE", "CHOCO"), EMPTY_SUPPORTS)
    check(run, solver, T4 + f"satisfy({constraint})", [range(4), range(2)], predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("If(y == 0, Then=t[i] == 0)", lambda i, y: y == 1 or t4(i) == 0),
    ("(t[i] < 2) | (y == 1)", lambda i, y: t4(i) < 2 or y == 1),
])
def test_element_on_integers_compared_with_integers_in_logical_expressions_with_mini(run, solver, constraint, predicate):
    # with -mini, in a logical expression, the element is replaced by an auxiliary variable (no unary table to be reified)
    check(run, solver, T4 + f"satisfy({constraint})", [range(4), range(2)], predicate, args=("-mini",))


@pytest.mark.parametrize("constraint, predicate", [
    ("If(y == 0, (t[i] == 0) & (z == 0), Then=i == 1)", lambda i, y, z: not (y == 0 and t4(i) == 0 and z == 0) or i == 1),
    ("If(y == 0, (t[i] == 0) | (z == 0), Then=i == 1)", lambda i, y, z: not (y == 0 and (t4(i) == 0 or z == 0)) or i == 1),
])
def test_element_on_integers_compared_with_integers_in_the_tests_of_if_with_mini(run, solver, constraint, predicate):
    # with -mini, in the tests of If(), negated when they are several, the element is replaced by an auxiliary variable
    code = T4 + "z = Var(dom=range(2))\n" + f"satisfy({constraint})"
    check(run, solver, code, [range(4), range(2), range(2)], predicate, args=("-mini",))


# the index i can take the value 3, outside the list t; the index j can take the value 2, outside the matrix m of identical rows
GUARDED = "t = cp_array([2, 2, 0])\ni = Var(dom=range(4))\nm = cp_array([[1, 2, 3], [1, 2, 3]])\nj = Var(dom=range(3))\nk = Var(dom=range(3))\ny = Var(dom=range(2))\n"


@pytest.mark.parametrize("constraint, predicate", [
    ("t[i] in {0, 2}", lambda i, j, k, y: i < 3),
    ("t[i] == 0", lambda i, j, k, y: i == 2),
    ("(t[i] != 5) | (y == 1)", lambda i, j, k, y: i < 3 or y == 1),
    ("~(t[i] == 2)", lambda i, j, k, y: i >= 2),
    ("m[j][k] == 1", lambda i, j, k, y: j < 2 and k == 0),
    ("m[j, k] < 5", lambda i, j, k, y: j < 2),
    ("~(m[j, k] == 2)", lambda i, j, k, y: j == 2 or k != 1),
    ("(m[j, k] < 5) | (y == 1)", lambda i, j, k, y: j < 2 or y == 1),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_integers_compared_with_integers_with_an_index_outside(run, solver, constraint, predicate, args):
    # the element does not hold when its index is outside the list (#282), even when the condition holds for all the integers
    check(run, solver, GUARDED + f"satisfy({constraint})", [range(4), range(3), range(3), range(2)], predicate, args)


@pytest.mark.parametrize("constraint, expected", [
    ("t[i] == 0", "in(i,set(1,3))"),
    ("t[i] < 2", "in(i,set(1,3))"),
    ("t[i] in {0, 2}", "in(i,set(1,2,3))"),
    ("t[i] not in range(1, 3)", "in(i,set(0,1,3))"),
    ("t[i].is_not_in({3})", "in(i,set(1,2,3))"),
    ("t[i] == 3", "eq(i,0)"),
    ("t[i] > 2", "eq(i,0)"),
])
def test_xcsp3_element_on_integers_compared_with_an_integer(run, constraint, expected):
    r = run(T4 + f"satisfy({constraint})")
    assert r.ok and r.xml.find("constraints/element") is None, r.report()
    assert "".join(r.xml.find("constraints/intension").text.split()) == expected, r.report()


@pytest.mark.parametrize("constraint, expected", [
    ("(t[i] < 2) | (y == 1)", "or(lt(aux_gb[0],2),y)"),
    ("~(t[i] == 0)", "ne(aux_gb[0],0)"),
    ("If(y == 1, Then=t[i] in {2, 3})", "imp(y,in(aux_gb[0],set(2,3)))"),
])
def test_xcsp3_element_on_integers_compared_with_an_integer_in_an_expression(run, constraint, expected):
    # in a larger expression, the element is replaced by an auxiliary variable: <value> aux </value>, which XCSP3-core allows
    r = run(T4 + f"satisfy({constraint})")
    element = r.xml.find("constraints/element")
    assert r.ok and element is not None and element.find("value").text.split() == ["aux_gb[0]"], r.report()
    assert "".join(r.xml.find("constraints/intension").text.split()) == expected, r.report()


def test_xcsp3_element_on_integers_compared_with_an_integer_in_a_list(run):
    # the elements posted directly in a list (a constant one being discarded) are unary constraints on their indexes
    r = run(T4 + "satisfy([t[i] < 2, t[i] in {0, 2, 3}, y == 1])")
    assert r.ok and r.xml.find(".//element") is None, r.report()
    assert ["".join(c.text.split()) for c in r.xml.iter("intension")] == ["in(i,set(1,3))", "eq(y,1)"], r.report()


def test_xcsp3_element_on_integers_compared_with_an_integer_with_mini(run):
    # in the mini-tracks, 'in' is not a primitive form of intension: a unary table is posted
    r = run(T4 + "satisfy(t[i] < 2)", args=("-mini",))
    assert r.ok and r.xml.find("constraints/element") is None, r.report()
    c = r.xml.find("constraints/extension")
    assert c is not None and (c.find("list").text.split(), c.find("supports").text.split()) == (["i"], ["1", "3"]), r.report()


# ----------------------------------------------------------------------------- element on a list of one term (#298)

# XCSP3-core requires at least two terms in the list of an element, and at least two rows and two columns in its matrix: the term itself, or an
# element on the row or the column, the other index being 0 (restricted when posted directly, the element being false otherwise in a logical
# expression, #282)
X2 = "x = VarArray(size=2, dom=range(3))\n"
Y4 = "y = Var(dom=range(4))\n"
M12 = "m = VarArray(size=[1, 2], dom=range(3))\n"
N21 = "n = VarArray(size=[2, 1], dom=range(3))\n"
D3, D4 = range(3), range(4)

ONE_TERM = [
    (X2 + "k = Var(0)\nsatisfy(x[:1][k] == 2)", [D3, D3, [0]], lambda a, b, k: a == 2),
    (X2 + Y4 + "k = Var(0)\nsatisfy(x[:1][k] == y)", [D3, D3, D4, [0]], lambda a, b, y, k: a == y),
    (Y4 + "k = Var(0)\nsatisfy(cp_array([2])[k] == y)", [D4, [0]], lambda y, k: y == 2),
    (X2 + Y4 + "k = Var(0)\nsatisfy((x[:1][k] == 2) | (y == 1))", [D3, D3, D4, [0]], lambda a, b, y, k: a == 2 or y == 1),
    (X2 + Y4 + "k = Var(0)\nsatisfy(x[:1][k] + y == 3)", [D3, D3, D4, [0]], lambda a, b, y, k: a + y == 3),
    (X2 + "k = Var(0)\nsatisfy(x[:1][k] in {1, 2})", [D3, D3, [0]], lambda a, b, k: a in (1, 2)),
    (X2 + Y4 + "k = Var(0)\nsatisfy((cp_array([2])[k] != y) | (x[0] == x[1]))", [D3, D3, D4, [0]], lambda a, b, y, k: y != 2 or a == b),
    (X2 + "k = Var(range(3))\nsatisfy(x[:1][k] == 2)", [D3, D3, D3], lambda a, b, k: k == 0 and a == 2),
    (X2 + Y4 + "k = Var(range(3))\nsatisfy((x[:1][k] == 2) | (y == 1))", [D3, D3, D4, D3], lambda a, b, y, k: k == 0 and a == 2 or y == 1),
    (X2 + Y4 + "k = Var(range(3))\nsatisfy(x[:1][k] + y == 3)", [D3, D3, D4, D3], lambda a, b, y, k: k == 0 and a + y == 3),
    (X2 + Y4 + "k = Var(range(3))\nsatisfy(Sum([x[:1][k], y]) == 3)", [D3, D3, D4, D3], lambda a, b, y, k: k == 0 and a + y == 3),
    (X2 + "k = Var(range(3))\nsatisfy(If(k < 1, Then=x[0] == cp_array([2])[k]))", [D3, D3, D3], lambda a, b, k: k >= 1 or a == 2),
    (X2 + "k = Var(range(3))\nsatisfy(If(k < 1, Then=x[0] == cp_array([x[1]])[k]))", [D3, D3, D3], lambda a, b, k: k >= 1 or a == b),
    (Y4 + "k = Var(0)\nj = Var(range(2))\nsatisfy(cp_array([[1, 3]])[k][j] == y)", [D4, [0], range(2)], lambda y, k, j: y == (1, 3)[j]),
    (Y4 + "k = Var(range(2))\nj = Var(0)\nsatisfy(cp_array([[1], [3]])[k][j] == y)", [D4, range(2), [0]], lambda y, k, j: y == (1, 3)[k]),
    (Y4 + "k = Var(range(2))\nj = Var(range(3))\nsatisfy(cp_array([[1], [3]])[k, j] == y)", [D4, range(2), D3], lambda y, k, j: j == 0 and y == (1, 3)[k]),
    (Y4 + "k = Var(0)\nj = Var(0)\nsatisfy(cp_array([[1]])[k][j] == y)", [D4, [0], [0]], lambda y, k, j: y == 1),
    (M12 + Y4 + "k = Var(0)\nj = Var(range(2))\nsatisfy(m[k][j] == y)", [D3, D3, D4, [0], range(2)], lambda a, b, y, k, j: y == (a, b)[j]),
    (M12 + Y4 + "k = Var(0)\nj = Var(range(2))\nsatisfy(m[k, j] == y)", [D3, D3, D4, [0], range(2)], lambda a, b, y, k, j: y == (a, b)[j]),
    (M12 + Y4 + "k = Var(range(3))\nj = Var(range(2))\nsatisfy(m[k][j] == y)", [D3, D3, D4, D3, range(2)],
     lambda a, b, y, k, j: k == 0 and y == (a, b)[j]),
    (M12 + Y4 + "k = Var(range(3))\nj = Var(range(2))\nsatisfy((m[k][j] == y) | (y == 0))", [D3, D3, D4, D3, range(2)],
     lambda a, b, y, k, j: k == 0 and y == (a, b)[j] or y == 0),
    (N21 + Y4 + "k = Var(range(2))\nj = Var(0)\nsatisfy(n[k][j] == y)", [D3, D3, D4, range(2), [0]], lambda a, b, y, k, j: y == (a, b)[k]),
    (N21 + Y4 + "k = Var(range(2))\nj = Var(range(3))\nsatisfy(n[k, j] == y)", [D3, D3, D4, range(2), D3],
     lambda a, b, y, k, j: j == 0 and y == (a, b)[k]),
    ("o = VarArray(size=[1, 1], dom=range(3))\n" + Y4 + "k = Var(range(2))\nsatisfy(o[k, k] == y)", [D3, D4, range(2)], lambda a, y, k: k == 0 and y == a),
    (Y4 + "k = Var(range(2))\nj = Var(range(2))\nsatisfy(cp_array([[1, 3]])[k][j] == y)", [D4, range(2), range(2)],
     lambda y, k, j: k == 0 and y == (1, 3)[j]),
    (X2 + Y4 + "k = Var(range(2))\nj = Var(range(2))\nsatisfy((cp_array([[1, 3]])[k][j] == y) | (x[0] == 0))", [D3, D3, D4, range(2), range(2)],
     lambda a, b, y, k, j: k == 0 and y == (1, 3)[j] or a == 0),
]
ONE_TERM_IDS = ["var_eq_int", "var_eq_var", "int_eq_var", "var_or", "var_term", "var_in", "int_ne_var_or", "outside_var_eq_int", "outside_var_or",
                "outside_var_term", "outside_var_sum", "outside_int_if", "outside_var_if", "row_int", "column_int", "outside_column_int", "cell_int",
                "row_var", "row_var_tuple", "outside_row_var", "outside_row_var_or", "column_var", "outside_column_var", "outside_cell_var",
                "outside_row_int", "outside_row_int_or"]


@pytest.mark.parametrize("code, domains, predicate", ONE_TERM, ids=ONE_TERM_IDS)
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_on_a_list_of_one_term(run, solver, code, domains, predicate, args):
    check(run, solver, code, domains, predicate, args)


@pytest.mark.parametrize("code, domains, predicate", ONE_TERM, ids=ONE_TERM_IDS)
def test_xcsp3_element_on_a_list_of_one_term_is_core(run, code, domains, predicate):
    # no list of one term, and no matrix of one row or one column
    r = run(code)
    assert r.ok, r.report()
    for c in r.xml.iter("element"):
        assert c.find("matrix") is None and c.find("list") is not None and len(c.find("list").text.split()) >= 2, r.report()


@pytest.mark.parametrize("code, expected", [
    (X2 + "k = Var(0)\nsatisfy(x[:1][k] == 2)", ["eq(x[0],2)"]),
    (X2 + Y4 + "k = Var(0)\nsatisfy(x[:1][k] + y == 3)", ["eq(add(x[0],y),3)"]),
    (X2 + "k = Var(range(3))\nsatisfy(x[:1][k] == 2)", ["eq(k,0)", "eq(x[0],aux_gb[0])", "eq(aux_gb[0],2)"]),
    (X2 + Y4 + "k = Var(range(3))\nsatisfy((x[:1][k] == 2) | (y == 1))", ["or(and(eq(k,0),eq(aux_gb[0],2)),eq(y,1))", "eq(x[0],aux_gb[0])"]),
    ("o = VarArray(size=[1, 1], dom=range(3))\n" + Y4 + "k = Var(range(2))\nsatisfy(o[k, k] == y)", ["eq(k,0)", "eq(o[0][0],aux_gb[0])", "eq(aux_gb[0],y)"]),
])
def test_xcsp3_element_on_a_list_of_one_term(run, code, expected):
    # the term itself (an auxiliary variable equal to it when its index can be outside the list)
    r = run(code)
    assert r.ok and r.xml.find(".//element") is None, r.report()
    assert ["".join(c.text.split()) for c in r.xml.iter("intension")] == expected, r.report()


@pytest.mark.parametrize("code, expected", [
    (M12 + Y4 + "k = Var(0)\nj = Var(range(2))\nsatisfy(m[k][j] == y)", "m[0][0] m[0][1]"),
    (N21 + Y4 + "k = Var(range(2))\nj = Var(0)\nsatisfy(n[k][j] == y)", "n[0][0] n[1][0]"),
    (N21 + Y4 + "k = Var(range(2))\nj = Var(0)\nsatisfy(n[k, j] == y)", "n[0][0] n[1][0]"),
    (Y4 + "k = Var(range(2))\nj = Var(0)\nsatisfy(cp_array([[1], [3]])[k][j] == y)", "1 3"),
])
def test_xcsp3_element_on_a_matrix_of_one_row_or_one_column(run, code, expected):
    # an element on the row or on the column
    r = run(code)
    c = r.xml.find("constraints/element")
    assert r.ok and c is not None and c.find("matrix") is None and " ".join(c.find("list").text.split()) == expected, r.report()


# --------------------------------------------------------------------------------------------------- invalid cases

INVALID = "x = VarArray(size=3, dom=range(4))\ni = Var(dom=range(3))\nv = Var(dom=range(5))\nt = cp_array([3, 0, 2])\ny = Var(dom=range(3))\n"


@pytest.mark.parametrize("constraint", [
    "x[i] == None",
    "x[i] == 'a'",
    "x[i] == 2.5",
    "x[i] == True",
    "x[i] == [1, 2]",
    "x[i] == {1: 2}",
    "x[i]",
    "t[i]",
    "x[i] | v",
    "~x[i]",
    "x[i] == s[0]",
    "s[i] == 'a'",
    "x[s[0]] == 2",
    "x[2.5] == 2",
    "x[:0][i] == 2",
    "[x[0], x[1]][i] == 2",
    "(x[0], x[1])[i] == 2",
    "cp_array(['a', 'b', 'c'])[i] == 2",
    "cp_array([True, False, True])[i] == v",
    "m[i][i][i] == 2",
    "m[i][i][0] == 2",
    "x[i] in {y, 2}",
    "x[i][0] == 2",
])
def test_invalid_element(run, constraint):
    code = INVALID + "s = VarArray(size=3, dom={'a', 'b'})\nm = VarArray(size=[3, 3, 3], dom=range(3))\n"
    assert_fails(run(code + f"satisfy({constraint})"))


@pytest.mark.parametrize("constraint, message", [
    ("x[:0][i] == 2", "A constraint Element on an empty list of variables is encountered"),
    ("x[i]", "is not a constraint: it must be subject to a condition"),
    ("t[i]", "is not a constraint: it must be subject to a condition"),
    ("x[i] | (v == 1)", "is not a constraint: it must be subject to a condition"),
    ("~t[i]", "is not a constraint: it must be subject to a condition"),
    ("x[i] in {y, 2}", "must be integers, which is not the case of y"),
    ("x[i] == [1, 2]", "cannot be compared with the list [1, 2]"),
    ("x[s[0]] == 2", "The index of a list must be an integer variable, which is not the case of s[0]"),
    ("m[i][s[0]] == 1", "The index of a matrix must be an integer variable, which is not the case of s[0]"),
    ("x[2.5] == 2", "The index of a list must be an integer, a variable or an expression, which is not the case of 2.5"),
    ("x[i] == s[0]", "A symbolic variable cannot be the operand of a condition, which is the case of s[0]"),
])
def test_invalid_element_message(run, constraint, message):
    code = INVALID + "s = VarArray(size=3, dom={'a', 'b'})\nm = VarArray(size=[3, 3], dom=range(2))\n"
    r = run(code + f"satisfy({constraint})")
    assert not r.ok and message in r.stdout, r.report()


# ----------------------------------------------------------------------------------------------- lists, matrices, conditions, member, -mini

DX = [range(4)] * 3 + [range(3), range(5)]


DT4V = [range(4), range(5)]


def xi(t):
    """The value of x[i] in a tuple of DX."""
    return t[t[3]]


def ti(t):
    """The value of t[i] in a tuple of DT4V."""
    return T[t[0]]


def mark(request, solver, reasons):
    """
    Marks the running test as failing because of a bug, or skips it for a case not handled by the solver, according to the reason given
    for the solver in reasons (a dict solver -> reason, the key "*" being for all the solvers).
    """
    reason = reasons.get(solver, reasons.get("*"))
    if reason in UNSUPPORTED:
        pytest.skip(reason)
    if reason is not None:
        request.applymarker(bug(reason))


@pytest.mark.parametrize("constraint, predicate", [
    ("x[i] == v", lambda t: xi(t) == t[4]),
    ("x[i] == 2", lambda t: xi(t) == 2),
    ("x[i] != 2", lambda t: xi(t) != 2),
    ("x[i] != v", lambda t: xi(t) != t[4]),
    ("x[i] < 2", lambda t: xi(t) < 2),
    ("x[i] < v", lambda t: xi(t) < t[4]),
    ("x[i] <= 1", lambda t: xi(t) <= 1),
    ("x[i] <= v", lambda t: xi(t) <= t[4]),
    ("x[i] > 2", lambda t: xi(t) > 2),
    ("x[i] > v", lambda t: xi(t) > t[4]),
    ("x[i] >= 1", lambda t: xi(t) >= 1),
    ("x[i] >= v", lambda t: xi(t) >= t[4]),
    ("x[i] in {1, 3}", lambda t: xi(t) in (1, 3)),
    ("x[i] in range(1, 3)", lambda t: xi(t) in (1, 2)),
    ("x[i] in range(0, 4, 2)", lambda t: xi(t) in (0, 2)),
    ("x[i] in [0, 3]", lambda t: xi(t) in (0, 3)),
    ("x[i] in (2,)", lambda t: xi(t) == 2),
    ("x[i] in {5, 6}", lambda t: False),
    ("x[i] not in {1, 3}", lambda t: xi(t) not in (1, 3)),
    ("x[i] not in range(1, 3)", lambda t: xi(t) not in (1, 2)),
    ("x[i] not in [0, 3]", lambda t: xi(t) not in (0, 3)),
    ("x[i] not in {2}", lambda t: xi(t) != 2),
    ("v == x[i]", lambda t: xi(t) == t[4]),
    ("2 == x[i]", lambda t: xi(t) == 2),
    ("2 < x[i]", lambda t: xi(t) > 2),
    ("v >= x[i]", lambda t: xi(t) <= t[4]),
    ("x[i] == v + 1", lambda t: xi(t) == t[4] + 1),
    ("x[i] <= v - 2", lambda t: xi(t) <= t[4] - 2),
    ("x[i] == abs(v - 2)", lambda t: xi(t) == abs(t[4] - 2)),
    ("x[i] == x[0]", lambda t: xi(t) == t[0]),
    ("x[i] > x[0]", lambda t: xi(t) > t[0]),
    ("x[i] == i", lambda t: xi(t) == t[3]),
    ("x[i] != i", lambda t: xi(t) != t[3]),
    ("x[i] == 7", lambda t: False),
    ("x[i] == -1", lambda t: False),
    ("x[i] == x[i]", lambda t: True),
    ("x[i] != x[i]", lambda t: False),
])
def test_element_conditions(run, solver, request, constraint, predicate):
    mark(request, solver, CONDITIONS_MARKS.get(constraint, {}))
    check(run, solver, X3V + f"satisfy({constraint})", DX, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("x[i] in set()", lambda t: False),
    ("x[i] in range(2, 2)", lambda t: False),
    ("x[i] in []", lambda t: False),
    ("x[i] not in set()", lambda t: True),
    ("x[i] not in range(2, 2)", lambda t: True),
])
def test_element_with_an_empty_set_of_values(run, solver, request, constraint, predicate):
    # never in an empty set: the constraint is false with 'in', and always true with 'not in'
    if " in " in constraint and "not in" not in constraint:
        bug_for(request, ("ACE", "CHOCO"), EMPTY_SUPPORTS)  # the constraint false, posted by a table with an empty set of supports
    check(run, solver, X3V + f"satisfy({constraint}, x[0] != 3)", DX, lambda *t: predicate(t) and t[0] != 3)


@pytest.mark.parametrize("constraint, predicate", [
    ("t[i] == v", lambda t: ti(t) == t[1]),
    ("t[i] == 0", lambda t: ti(t) == 0),
    ("t[i] == 2", lambda t: ti(t) == 2),
    ("t[i] != 0", lambda t: ti(t) != 0),
    ("t[i] != v", lambda t: ti(t) != t[1]),
    ("t[i] < v", lambda t: ti(t) < t[1]),
    ("t[i] < 2", lambda t: ti(t) < 2),
    ("t[i] >= 2", lambda t: ti(t) >= 2),
    ("t[i] > v", lambda t: ti(t) > t[1]),
    ("t[i] in {0, 2}", lambda t: ti(t) in (0, 2)),
    ("t[i] not in {0, 2}", lambda t: ti(t) not in (0, 2)),
    ("t[i] in range(1, 3)", lambda t: ti(t) in (1, 2)),
    ("v == t[i]", lambda t: ti(t) == t[1]),
    ("t[i] == v + 1", lambda t: ti(t) == t[1] + 1),
    ("t[i] == i", lambda t: ti(t) == t[0]),
    ("t[i] == 7", lambda t: False),
])
def test_element_on_integers(run, solver, request, constraint, predicate):
    mark(request, solver, INTEGERS_MARKS.get(constraint, {}))
    check(run, solver, T4V + f"satisfy({constraint})", DT4V, lambda *t: predicate(t))


@pytest.mark.parametrize("values, domain", [("[-2, 5, -2]", range(-3, 6)), ("[7, 1]", range(8)), ("[0, 1, 0, 1]", range(2))])
def test_element_on_different_integers(run, solver, values, domain):
    lst = eval(values)
    check(run, solver, f"t = cp_array({values})\ni = Var(dom=range({len(lst)}))\nv = Var(dom={domain!r})\nsatisfy(t[i] == v)",
          [range(len(lst)), domain], lambda i, v: lst[i] == v)


@pytest.mark.parametrize("code, domains, predicate", [
    # index with holes
    ("x = VarArray(size=3, dom=range(3))\ni = Var(dom={0, 2})\nsatisfy(x[i] == 1)", [range(3)] * 3 + [[0, 2]], lambda *t: t[t[3]] == 1),
    # index given by a variable without domain (its domain becomes the indexes of the list)
    ("x = VarArray(size=3, dom=range(3))\ni = Var(id='i')\nsatisfy(x[i] == 1)", [range(3)] * 3 + [range(3)], lambda *t: t[t[3]] == 1),
    # index of a variable array
    pytest.param("x = VarArray(size=3, dom=range(3))\nsatisfy(x[x[0]] == 2)", [range(3)] * 3, lambda *t: t[t[0]] == 2, id="x[x[0]] == 2"),
    ("x = VarArray(size=3, dom=range(3))\nsatisfy(x[x[2]] == x[1])", [range(3)] * 3, lambda *t: t[t[2]] == t[1]),
    ("x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(3))\nsatisfy(x[x[i]] == 2)", [range(3)] * 4, lambda *t: t[t[t[3]]] == 2),
    ("t = cp_array([2, 0, 1])\nx = VarArray(size=3, dom=range(3))\nsatisfy(t[x[0]] == x[1])", [range(3)] * 3, lambda *t: (2, 0, 1)[t[0]] == t[1]),
    ("t = cp_array([2, 0, 1])\nx = VarArray(size=3, dom=range(3))\ni = Var(dom=range(3))\nsatisfy(x[t[i]] == 1)", [range(3)] * 4,
     lambda *t: t[(2, 0, 1)[t[3]]] == 1),
    ("t = cp_array([2, 0, 1])\ni = Var(dom=range(3))\nv = Var(dom=range(3))\nsatisfy(t[t[i]] == v)", [range(3)] * 2,
     lambda i, v: (2, 0, 1)[(2, 0, 1)[i]] == v),
    # index given by a 0/1 variable, or a Boolean expression
    ("x = VarArray(size=2, dom=range(3))\nb = Var(dom={0, 1})\nsatisfy(x[b] == 2)", [range(3)] * 2 + [range(2)], lambda *t: t[t[2]] == 2),
    ("x = VarArray(size=2, dom=range(3))\ni = Var(dom=range(3))\nsatisfy(x[i == 1] == 2)", [range(3)] * 2 + [range(3)],
     lambda *t: t[int(t[2] == 1)] == 2),
])
def test_element_with_variables_as_indexes(run, solver, request, code, domains, predicate):
    if "satisfy(x[x[0]] == 2)" in code:
        bug_for(request, "COSOCO", COSOCO_INDEX_IN_LIST)
    check(run, solver, code, domains, predicate)


@pytest.mark.parametrize("index, values, predicate", [
    ("j + 1", "j = Var(dom=range(2))", lambda *t: t[t[3] + 1] == 2),
    ("j - 1", "j = Var(dom=range(1, 4))", lambda *t: t[t[3] - 1] == 2),
    ("2 * j", "j = Var(dom=range(2))", lambda *t: t[2 * t[3]] == 2),
    ("j % 3", "j = Var(dom=range(5))", lambda *t: t[t[3] % 3] == 2),
    ("abs(j - 1)", "j = Var(dom=range(3))", lambda *t: t[abs(t[3] - 1)] == 2),
    ("2 - j", "j = Var(dom=range(3))", lambda *t: t[2 - t[3]] == 2),
    ("j + 0", "j = Var(dom=range(3))", lambda *t: t[t[3]] == 2),
    ("1 * j", "j = Var(dom=range(3))", lambda *t: t[t[3]] == 2),
    ("j // 2", "j = Var(dom=range(6))", lambda *t: t[t[3] // 2] == 2),
    ("Sum(b)", "b = VarArray(size=2, dom={0, 1})", lambda *t: t[t[3] + t[4]] == 2),
    ("Maximum(b)", "b = VarArray(size=2, dom={0, 1})", lambda *t: t[max(t[3], t[4])] == 2),
    ("Count(b, value=0)", "b = VarArray(size=2, dom={0, 1})", lambda *t: t[(t[3] == 0) + (t[4] == 0)] == 2),
])
def test_element_with_expressions_as_indexes(run, solver, index, values, predicate):
    # an expression as index is replaced by an auxiliary variable
    nb = 2 if values.startswith("b") else 1
    domain = eval(values.partition("dom=")[2][:-1])
    check(run, solver, f"x = VarArray(size=3, dom=range(3))\n{values}\nsatisfy(x[{index}] == 2)", [range(3)] * 3 + [domain] * nb, predicate)


@pytest.mark.parametrize("code, domains, predicate", [
    ("x = VarArray(size=3, dom=range(3))\ni = Var(dom=range(5))\nsatisfy(x[i] == 2)", [range(3)] * 3 + [range(5)], lambda *t: t[3] < 3 and t[t[3]] == 2),
    ("x = VarArray(size=3, dom=range(3))\ni = Var(dom={-1, 2})\nsatisfy(x[i] == 2)", [range(3)] * 3 + [[-1, 2]], lambda *t: t[3] == 2 and t[2] == 2),
    ("x = VarArray(size=3, dom=range(3))\nj = Var(dom=range(3))\nsatisfy(x[j + 1] == 2)", [range(3)] * 4, lambda *t: t[3] < 2 and t[t[3] + 1] == 2),
    ("x = VarArray(size=3, dom=range(3))\nj = Var(dom=range(3))\nsatisfy(x[j - 1] == 2)", [range(3)] * 4, lambda *t: t[3] > 0 and t[t[3] - 1] == 2),
    ("t = cp_array([3, 0, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(t[i] == v)", [range(4)] * 2, lambda i, v: i < 3 and (3, 0, 2)[i] == v),
    ("c = cp_array([2, 2, 2])\ni = Var(dom=range(4))\nv = Var(dom=range(4))\nsatisfy(c[i] == v)", [range(4)] * 2, lambda i, v: i < 3 and v == 2),
    ("m = VarArray(size=[2, 2], dom=range(2))\nj = Var(dom=range(3))\nk = Var(dom=range(2))\nsatisfy(m[j][k] == 1)", [range(2)] * 4 + [range(3), range(2)],
     lambda *t: t[4] < 2 and t[2 * t[4] + t[5]] == 1),
    ("m = VarArray(size=[2, 2], dom=range(2))\nj = Var(dom=range(2))\nk = Var(dom=range(2))\nsatisfy(m[j][k + 1] == 1)", [range(2)] * 6,
     lambda *t: t[5] < 1 and t[2 * t[4] + t[5] + 1] == 1),
    ("m = VarArray(size=[2, 2], dom=range(2))\nj = Var(dom=range(2))\nk = Var(dom=range(2))\nsatisfy(m[j, k + 1] == 1)", [range(2)] * 6,
     lambda *t: t[5] < 1 and t[2 * t[4] + t[5] + 1] == 1),
    ("t = cp_array([[1, 2], [1, 2]])\nj = Var(dom=range(3))\nk = Var(dom=range(2))\nv = Var(dom=range(3))\nsatisfy(t[j][k] == v)", [range(3), range(2), range(3)],
     lambda j, k, v: j < 2 and (1, 2)[k] == v),
])
def test_element_with_an_index_outside_the_list_and_the_option(run, solver, code, domains, predicate):
    # with -force_element_index, the index cannot take a value outside the indexes of the list
    check(run, solver, code, domains, predicate, args=("-force_element_index",))


@pytest.mark.parametrize("code, domains, predicate", [
    ("x = VarArray(size=4, dom=range(3))\nj = Var(dom=range(3))\nsatisfy(x[1:][j] == 2)", [range(3)] * 4 + [range(3)], lambda *t: t[1 + t[4]] == 2),
    ("x = VarArray(size=4, dom=range(3))\nj = Var(dom=range(2))\nsatisfy(x[::2][j] == 2)", [range(3)] * 4 + [range(2)], lambda *t: t[2 * t[4]] == 2),
    ("x = VarArray(size=4, dom=range(3))\nj = Var(dom=range(2))\nsatisfy(x[:2][j] == 2)", [range(3)] * 4 + [range(2)], lambda *t: t[t[4]] == 2),
    ("x = VarArray(size=4, dom=range(3))\nj = Var(dom=range(2))\nsatisfy(x[2:][j] == x[0])", [range(3)] * 4 + [range(2)], lambda *t: t[2 + t[4]] == t[0]),
    # repeated variables
    pytest.param("x = VarArray(size=2, dom=range(3))\nj = Var(dom=range(3))\nsatisfy(cp_array(x[0], x[0], x[1])[j] == 2)", [range(3)] * 2 + [range(3)],
                 lambda *t: (t[0], t[0], t[1])[t[2]] == 2, id="repeated variables"),
    # the index in the list
    ("x = VarArray(size=2, dom=range(3))\nj = Var(dom=range(3))\nsatisfy(cp_array(x[0], x[1], j)[j] == 2)", [range(3)] * 3,
     lambda *t: (t[0], t[1], t[2])[t[2]] == 2),
    # variables and integers
    ("x = VarArray(size=2, dom=range(3))\nj = Var(dom=range(3))\nv = Var(dom=range(3))\nsatisfy(cp_array(x[0], 2, x[1])[j] == v)", [range(3)] * 4,
     lambda *t: (t[0], 2, t[1])[t[2]] == t[3]),
    # expressions
    ("x = VarArray(size=2, dom=range(3))\nj = Var(dom=range(3))\nv = Var(dom=range(4))\nsatisfy(cp_array(x[0] + 1, x[1], x[0])[j] == v)",
     [range(3)] * 3 + [range(4)], lambda *t: (t[0] + 1, t[1], t[0])[t[2]] == t[3]),
    # variables of different domains
    ("x = VarArray(size=3, dom=lambda a: range(a + 1))\nj = Var(dom=range(3))\nv = Var(dom=range(3))\nsatisfy(x[j] == v)",
     [range(1), range(2), range(3), range(3), range(3)], lambda *t: t[t[3]] == t[4]),
    ("x = VarArray(size=3, dom=range(-2, 2))\nj = Var(dom=range(3))\nv = Var(dom=range(-3, 3))\nsatisfy(x[j] == v)",
     [range(-2, 2)] * 3 + [range(3), range(-3, 3)], lambda *t: t[t[3]] == t[4]),
    ("b = VarArray(size=3, dom={0, 1})\nj = Var(dom=range(3))\nsatisfy(b[j] == 1)", [range(2)] * 3 + [range(3)], lambda *t: t[t[3]] == 1),
    ("b = VarArray(size=3, dom={0, 1})\nj = Var(dom=range(3))\nsatisfy(b[j])", [range(2)] * 3 + [range(3)], lambda *t: t[t[3]] == 1),
    ("t = cp_array([0, 1, 1])\nj = Var(dom=range(3))\nsatisfy(t[j])", [range(3)], lambda j: j > 0),
    ("z = VarArray(size=3, dom={0, 2, 5})\nj = Var(dom=range(3))\nv = Var(dom=range(6))\nsatisfy(z[j] == v)", [[0, 2, 5]] * 3 + [range(3), range(6)],
     lambda *t: t[t[3]] == t[4]),
])
def test_element_lists(run, solver, request, code, domains, predicate):
    if "cp_array(x[0], x[0], x[1])" in code:
        mark(request, solver, {"ACE": ACE_REPEATED, "COSOCO": COSOCO_REPEATED})
    check(run, solver, code, domains, predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("m[j][k] == v", lambda t: mjk(t) == t[8]),
    ("m[j][k] == 1", lambda t: mjk(t) == 1),
    ("m[j][k] != 1", lambda t: mjk(t) != 1),
    ("m[j][k] != v", lambda t: mjk(t) != t[8]),
    ("m[j][k] < v", lambda t: mjk(t) < t[8]),
    ("m[j][k] >= v", lambda t: mjk(t) >= t[8]),
    ("m[j][k] > 0", lambda t: mjk(t) > 0),
    ("m[j][k] in {1, 2}", lambda t: mjk(t) in (1, 2)),
    ("m[j][k] in range(1, 3)", lambda t: mjk(t) in (1, 2)),
    ("m[j][k] not in {0}", lambda t: mjk(t) != 0),
    ("v == m[j][k]", lambda t: mjk(t) == t[8]),
    ("m[j][k] == j", lambda t: mjk(t) == t[6]),
    ("m[j][k] == m[0][0]", lambda t: mjk(t) == t[0]),
    ("m[j][k] == v - 1", lambda t: mjk(t) == t[8] - 1),
    ("m[j][k] == 2", lambda t: False),
    ("m[j, k] == v", lambda t: mjk(t) == t[8]),
    ("m[j][0] == v", lambda t: t[3 * t[6]] == t[8]),
    ("m[1][k] == v", lambda t: t[3 + t[7]] == t[8]),
    ("m[j, 2] == v", lambda t: t[3 * t[6] + 2] == t[8]),
    ("m[0, k] == v", lambda t: t[t[7]] == t[8]),
    ("m[:, 1][j] == v", lambda t: t[3 * t[6] + 1] == t[8]),
    ("m[j][2 - k] == v", lambda t: t[3 * t[6] + 2 - t[7]] == t[8]),
    ("m[1 - j][k] == v", lambda t: t[3 * (1 - t[6]) + t[7]] == t[8]),
    ("m[j][j] == v", lambda t: t[3 * t[6] + t[6]] == t[8]),
    ("m[j][k] + v == 2", lambda t: mjk(t) + t[8] == 2),
])
def test_element_on_a_matrix(run, solver, request, constraint, predicate):
    mark(request, solver, MATRIX_MARKS.get(constraint, {}))
    check(run, solver, MJK + f"satisfy({constraint})", DMJK, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("t[j][k] == v", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] == v),
    ("t[j][k] == 5", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] == 5),
    ("t[j][k] in {1, 5}", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] in (1, 5)),
    ("t[j][k] < v", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] < v),
    ("t[j, k] == v", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] == v),
    ("t[j][1] == v", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][1] == v),
    ("t[0][k] == v", lambda j, k, v: (1, 2, 3)[k] == v),
    ("t[j][k] == j + k", lambda j, k, v: ((1, 2, 3), (4, 5, 6))[j][k] == j + k),
    ("u[j][k] == v", lambda j, k, v: (1, 2, 0)[k] == v),
])
def test_element_on_a_matrix_of_integers(run, solver, request, constraint, predicate):
    mark(request, solver, {"t[j][k] == 5": {"COSOCO": COSOCO_MATRIX_VALUE}, "t[j][k] in {1, 5}": {"COSOCO": COSOCO_UNSUPPORTED_MATRIX},
                           "t[j][k] < v": {"COSOCO": COSOCO_UNSUPPORTED_MATRIX}}.get(constraint, {}))
    code = "t = cp_array([[1, 2, 3], [4, 5, 6]])\nu = cp_array([[1, 2, 0], [1, 2, 0]])\nj = Var(dom=range(2))\nk = Var(dom=range(3))\nv = Var(dom=range(7))\n"
    check(run, solver, code + f"satisfy({constraint})", [range(2), range(3), range(7)], predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("x[i] + v == 5", lambda t: xi(t) + t[4] == 5),
    ("x[i] * 2 == v", lambda t: xi(t) * 2 == t[4]),
    ("abs(x[i] - v) > 1", lambda t: abs(xi(t) - t[4]) > 1),
    ("x[i] + 1 == v", lambda t: xi(t) + 1 == t[4]),
    ("v - x[i] == 1", lambda t: t[4] - xi(t) == 1),
    ("-x[i] == -2", lambda t: xi(t) == 2),
    ("x[i] // 2 == 1", lambda t: xi(t) // 2 == 1),
    ("x[i] % 2 == 1", lambda t: xi(t) % 2 == 1),
    ("max(x[i], v) == 3", lambda t: max(xi(t), t[4]) == 3),
    ("x[i] + x[0] == 5", lambda t: xi(t) + t[0] == 5),
    ("x[i] + x[i] == 4", lambda t: xi(t) == 2),
    ("x[i] + x[2 - i] == 3", lambda t: xi(t) + t[2 - t[3]] == 3),
    ("x[i] < x[2 - i]", lambda t: xi(t) < t[2 - t[3]]),
    ("x[i] == x[2 - i]", lambda t: xi(t) == t[2 - t[3]]),
])
def test_element_as_a_term(run, solver, constraint, predicate):
    # the element is replaced by an auxiliary variable
    check(run, solver, X3V + f"satisfy({constraint})", DX, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("Sum(t[x[a]] for a in range(3)) == 3", lambda *x: sum((2, 0, 1)[a] for a in x) == 3),
    ("Sum(t[x[a]] * (a + 1) for a in range(3)) == 4", lambda *x: sum((2, 0, 1)[x[a]] * (a + 1) for a in range(3)) == 4),
    ("AllDifferent(t[x[a]] for a in range(3))", lambda *x: len({(2, 0, 1)[a] for a in x}) == 3),
    ("Maximum(t[x[a]] for a in range(3)) == 1", lambda *x: max((2, 0, 1)[a] for a in x) == 1),
    ("Count([t[x[0]], t[x[1]]], value=2) == 1", lambda *x: [(2, 0, 1)[x[0]], (2, 0, 1)[x[1]]].count(2) == 1),
    pytest.param("NValues(t[x[a]] for a in range(3)) == 2", lambda *x: len({(2, 0, 1)[a] for a in x}) == 2, id="NValues"),
    ("Sum(x[x[a]] for a in range(2)) == 3", lambda *x: x[x[0]] + x[x[1]] == 3),
    ("AllDifferent(x[x[a]] for a in range(3))", lambda *x: len({x[a] for a in x}) == 3),
    ("[t[x[a]] == a for a in range(3)]", lambda *x: all((2, 0, 1)[x[a]] == a for a in range(3))),
    ("[x[x[a]] != a for a in range(3)]", lambda *x: all(x[x[a]] != a for a in range(3))),
])
def test_elements_in_global_constraints(run, solver, request, constraint, predicate):
    if constraint.startswith("NValues"):
        bug_for(request, "ACE", ACE_EQ)
    check(run, solver, "t = cp_array([2, 0, 1])\nx = VarArray(size=3, dom=range(3))\n" + f"satisfy({constraint})", [range(3)] * 3, predicate)


def test_element_in_a_function(run, solver):
    check(run, solver, X3V + "def c(a):\n    return x[i] != a\n\nsatisfy(c(a) for a in range(2))", DX, lambda *t: xi(t) not in (0, 1))


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[i] == 2) | (v == 1)", lambda t: xi(t) == 2 or t[4] == 1),
    ("(x[i] == 2) & (v == 1)", lambda t: xi(t) == 2 and t[4] == 1),
    ("~(x[i] == 2)", lambda t: xi(t) != 2),
    ("~(x[i] <= v)", lambda t: xi(t) > t[4]),
    ("imply(x[i] == 2, v == 1)", lambda t: xi(t) != 2 or t[4] == 1),
    ("iff(x[i] == 2, v == 1)", lambda t: (xi(t) == 2) == (t[4] == 1)),
    ("xor(x[i] == 2, v == 1)", lambda t: (xi(t) == 2) != (t[4] == 1)),
    ("If(x[i] == 2, Then=v == 1)", lambda t: xi(t) != 2 or t[4] == 1),
    ("If(v == 1, Then=x[i] == 2, Else=x[i] == 0)", lambda t: xi(t) == (2 if t[4] == 1 else 0)),
    ("either(x[i] == 2, v == 1)", lambda t: xi(t) == 2 or t[4] == 1),
    ("both(x[i] >= 1, v == 1)", lambda t: xi(t) >= 1 and t[4] == 1),
    ("disjunction(x[i] == a for a in [0, 3])", lambda t: xi(t) in (0, 3)),
    ("conjunction(x[i] != 0, x[i] != 3)", lambda t: xi(t) in (1, 2)),
    ("(x[i] == v) | (v == 0)", lambda t: xi(t) == t[4] or t[4] == 0),
    ("(x[i] < v) | (x[0] == 3)", lambda t: xi(t) < t[4] or t[0] == 3),
    ("(x[i] in {1, 3}) | (v == 1)", lambda t: xi(t) in (1, 3) or t[4] == 1),
    ("(x[i] not in {1, 3}) | (v == 1)", lambda t: xi(t) not in (1, 3) or t[4] == 1),
    ("(x[i] == 2) == (v == 1)", lambda t: (xi(t) == 2) == (t[4] == 1)),
    ("(x[i] + 1 == v) | (v == 0)", lambda t: xi(t) + 1 == t[4] or t[4] == 0),
    ("(x[i] == 2) | (x[2 - i] == 2)", lambda t: xi(t) == 2 or t[2 - t[3]] == 2),
])
def test_element_in_logical_expressions(run, solver, constraint, predicate):
    # the element is replaced by an auxiliary variable
    check(run, solver, X3V + f"satisfy({constraint})", DX, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("(t[i] == v) | (v == 1)", lambda t: ti(t) == t[1] or t[1] == 1),
    ("~(t[i] == v)", lambda t: ti(t) != t[1]),
    ("imply(v == 1, t[i] == 0)", lambda t: t[1] != 1 or ti(t) == 0),
])
def test_element_on_integers_in_logical_expressions(run, solver, constraint, predicate):
    check(run, solver, T4V + f"satisfy({constraint})", DT4V, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("(m[j][k] == 1) | (v == 1)", lambda t: mjk(t) == 1 or t[8] == 1),
    ("~(m[j][k] == v)", lambda t: mjk(t) != t[8]),
    ("imply(v == 2, m[j][k] == 0)", lambda t: t[8] != 2 or mjk(t) == 0),
])
def test_element_on_a_matrix_in_logical_expressions(run, solver, request, constraint, predicate):
    bug_for(request, "CHOCO", CHOCO_MATRIX)
    check(run, solver, MJK + f"satisfy({constraint})", DMJK, lambda *t: predicate(t))


@pytest.mark.parametrize("constraint, predicate", [
    ("b[i] | b[2 - i]", lambda *t: t[t[3]] == 1 or t[2 - t[3]] == 1),
    ("b[i] & (b[0] == 0)", lambda *t: t[t[3]] == 1 and t[0] == 0),
    ("b[i] & b[2 - i]", lambda *t: t[t[3]] == 1 and t[2 - t[3]] == 1),
    ("~b[i]", lambda *t: t[t[3]] == 0),
    ("b[i] ^ b[0]", lambda *t: t[t[3]] != t[0]),
    ("b[0] | b[i]", lambda *t: t[0] == 1 or t[t[3]] == 1),
    ("imply(b[0], b[i])", lambda *t: t[0] == 0 or t[t[3]] == 1),
    ("cp_array([0, 1, 1])[i] | b[0]", lambda *t: t[3] > 0 or t[0] == 1),
    ("~cp_array([0, 1, 1])[i]", lambda *t: t[3] == 0),
])
def test_element_on_01_variables_in_logical_expressions(run, solver, constraint, predicate):
    # the element of a list of 0/1 variables (or integers) is a Boolean (#291)
    check(run, solver, "b = VarArray(size=3, dom={0, 1})\ni = Var(dom=range(3))\n" + f"satisfy({constraint})", [range(2)] * 3 + [range(3)], predicate)


def at(t, k):
    """The value of x[k] in a tuple (x[0], x[1], x[2], j, v), or None when k is not an index of x."""
    return t[k] if 0 <= k < 3 else None


def ne(a, b):
    """a != b for the value a of an element, which is false when the element is not defined (its index being outside the list)."""
    return a is not None and a != b


@pytest.mark.parametrize("constraint, predicate", [
    ("(t[j] == 2) | (j == 3)", lambda j, v: (0, 2)[j] == 2 if 0 <= j < 2 else j == 3),
    ("If(j >= 2, Then=t[j - 2] == 2)", lambda j, v: j < 2 or (0 <= j - 2 < 2 and (0, 2)[j - 2] == 2)),
    ("~(t[j] == 0)", lambda j, v: not (0 <= j < 2 and (0, 2)[j] == 0)),
    ("(t[j] in {0, 2}) | (v == 1)", lambda j, v: 0 <= j < 2 or v == 1),
    ("(t[j] == v) | (v == 1)", lambda j, v: (0 <= j < 2 and (0, 2)[j] == v) or v == 1),
    ("t[j] == 2", lambda j, v: 0 <= j < 2 and (0, 2)[j] == 2),
])
def test_element_on_integers_with_an_index_outside_the_list_in_logical_expressions(run, solver, constraint, predicate):
    check(run, solver, "t = cp_array([0, 2])\nj = Var(dom=range(-1, 4))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})", [range(-1, 4), range(3)],
          predicate, args=("-force_element_index",))


def mat(t, j, k):
    """The value of m[j][k] in a tuple (m[0][0], m[0][1], m[1][0], m[1][1], j, k), or None when (j, k) is not a cell of m."""
    return t[2 * j + k] if 0 <= j < 2 and 0 <= k < 2 else None


@pytest.mark.parametrize("constraint, predicate", [
    ("(x[j] + 1 == v) | (j == 3)", lambda *t: (t[3] < 3 and t[t[3]] + 1 == t[4]) or t[3] == 3),
    ("imply(v == 1, x[j] * 2 == v)", lambda *t: t[4] != 1 or (t[3] < 3 and t[t[3]] * 2 == t[4])),
    ("(x[j] == x[j - 1]) | (j == 3)", lambda *t: (1 <= t[3] < 3 and t[t[3]] == t[t[3] - 1]) or t[3] == 3),
])
@pytest.mark.parametrize("args", [(), ("-force_element_index",)], ids=["warning", "option"])
def test_element_with_an_index_outside_the_list_as_a_term_in_logical_expressions(run, solver, constraint, predicate, args):
    # an element whose index can be outside the list, used as a term in a logical expression, makes its Boolean context false (#282, #284)
    check(run, solver, "x = VarArray(size=3, dom=range(3))\nj = Var(dom=range(4))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})",
          [range(3)] * 3 + [range(4), range(3)], predicate, args=args)


@pytest.mark.parametrize("constraint, predicate", [
    pytest.param("v in x", lambda *t: t[4] in t[:4], id="v in x"),
    ("v in x[:3]", lambda *t: t[4] in t[:3]),
    ("v in x[:2]", lambda *t: t[4] in t[:2]),
    ("v in x[:1]", lambda *t: t[4] == t[0]),
    ("v not in [x[0]]", lambda *t: t[4] != t[0]),
    pytest.param("v in {x[0], x[1], x[2], x[3]}", lambda *t: t[4] in t[:4], id="v in a set"),
    ("v in [x[0], x[1], x[2], x[3]]", lambda *t: t[4] in t[:4]),
    ("v in [x[0], x[1]]", lambda *t: t[4] in t[:2]),
    ("v in (x[0], x[1], x[2], x[3])", lambda *t: t[4] in t[:4]),
    ("v in [x[0], x[1], x[2], x[3], 2]", lambda *t: t[4] in t[:4] + (2,)),
    ("v in [2, x[0]]", lambda *t: t[4] in (2, t[0])),
    ("v in {x[0], 2}", lambda *t: t[4] in (2, t[0])),
    ("v not in [x[0], 2]", lambda *t: t[4] not in (2, t[0])),
    ("v not in x", lambda *t: t[4] not in t[:4]),
    ("v not in [x[0], x[1], x[2], x[3]]", lambda *t: t[4] not in t[:4]),
    ("1 in x", lambda *t: 1 in t[:4]),
    ("1 not in x", lambda *t: 1 not in t[:4]),
    ("v + 1 in x", lambda *t: t[4] + 1 in t[:4]),
    ("v + 1 not in x", lambda *t: t[4] + 1 not in t[:4]),
    ("abs(v - 1) in x[:2]", lambda *t: abs(t[4] - 1) in t[:2]),
    ("x[0] in x[1:]", lambda *t: t[0] in t[1:4]),
])
def test_element_member(run, solver, request, constraint, predicate):
    # v in x (without index) holds iff v is equal to one variable of x
    if constraint in ("v in x", "v in {x[0], x[1], x[2], x[3]}", "v in [x[0], x[1], x[2], x[3]]", "v in (x[0], x[1], x[2], x[3])", "v + 1 in x"):  # element without index
        mark(request, solver, {"ACE": ACE_MEMBER, "CHOCO": CHOCO_MEMBER, "COSOCO": COSOCO_UNSUPPORTED_MEMBER})
    check(run, solver, "x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})", [range(2)] * 4 + [range(3)], predicate)


@pytest.mark.parametrize("constraint, predicate", [
    ("(v in y) | (v == 0)", lambda *t: t[6] in t[:6] or t[6] == 0),
    ("(v not in y) | (y[0] == 1)", lambda *t: t[6] not in t[:6] or t[0] == 1),
])
def test_element_member_of_many_variables_in_logical_expressions(run, solver, request, constraint, predicate):
    if "not" not in constraint:
        bug_for(request, "COSOCO", COSOCO_IN_SET)
    check(run, solver, "y = VarArray(size=6, dom=range(2))\nv = Var(dom=range(3))\n" + f"satisfy({constraint}, Sum(y) <= 2)", [range(2)] * 6 + [range(3)],
          lambda *t: predicate(*t) and sum(t[:6]) <= 2)


@pytest.mark.parametrize("constraint, predicate", [
    ("v in m", lambda *t: t[4] in t[:4]),
    ("v in [m[0], m[1]]", lambda *t: t[4] in t[:4]),
    ("v not in m", lambda *t: t[4] not in t[:4]),
    ("1 in m", lambda *t: 1 in t[:4]),
])
def test_element_member_of_a_two_dimensional_list(run, solver, request, constraint, predicate):
    # the variables of a two-dimensional list are considered (#287)
    if constraint in ("v in m", "v in [m[0], m[1]]"):  # an element without index
        mark(request, solver, {"ACE": ACE_MEMBER, "CHOCO": CHOCO_MEMBER, "COSOCO": COSOCO_UNSUPPORTED_MEMBER})
    check(run, solver, "m = VarArray(size=[2, 2], dom=range(2))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})", [range(2)] * 4 + [range(3)], predicate)


@pytest.mark.parametrize("objective, function", [
    ("minimize(x[i])", lambda *t: t[t[3]]),
    ("maximize(x[i])", lambda *t: t[t[3]]),
    ("minimize(x[i] + v)", lambda *t: t[t[3]] + t[4]),
    ("maximize(x[i] * 2 - v)", lambda *t: t[t[3]] * 2 - t[4]),
    ("maximize(Sum(x[i], x[0]))", lambda *t: t[t[3]] + t[0]),
])
def test_element_as_objective(run, solver, objective, function):
    r = run(X3V + "satisfy(x[0] != x[1], x[1] != x[2], v != x[2])\n" + objective, solver=solver)
    assert_optimum(r, brute_force(DX, lambda *t: t[0] != t[1] and t[1] != t[2] and t[4] != t[2]), function, maximize=objective.startswith("maximize"))


@pytest.mark.parametrize("objective, function", [
    ("minimize(t[i])", lambda i, v: T[i]),
    ("maximize(t[i] - v)", lambda i, v: T[i] - v),
    ("maximize(t[i])", lambda i, v: T[i]),
])
def test_element_on_integers_as_objective(run, solver, objective, function):
    r = run(T4V + "satisfy(i != 0, v != 2)\n" + objective, solver=solver)
    assert_optimum(r, brute_force(DT4V, lambda i, v: i != 0 and v != 2), function, maximize=objective.startswith("maximize"))


@pytest.mark.parametrize("constraint, predicate", [
    ("x[i].among({1, 3})", lambda t: xi(t) in (1, 3)),
    ("x[i].is_in(range(1, 3))", lambda t: xi(t) in (1, 2)),
    ("x[i].not_among({1, 3})", lambda t: xi(t) not in (1, 3)),
    ("x[i].is_not_in([0])", lambda t: xi(t) != 0),
])
def test_element_methods(run, solver, request, constraint, predicate):
    mark(request, solver, {"x[i].is_in(range(1, 3))": {"CHOCO": CHOCO_INTERVAL, "COSOCO": COSOCO_IN_INTERVAL},
                           "x[i].not_among({1, 3})": {"COSOCO": COSOCO_NOTIN}, "x[i].is_not_in([0])": {"COSOCO": COSOCO_NOTIN}}.get(constraint, {}))
    check(run, solver, X3V + f"satisfy({constraint})", DX, lambda *t: predicate(t))


@pytest.mark.parametrize("code, solution", [
    ("x = VarArray(size=4, dom=range(5))\ni = Var(range(4))\nv = Var(range(5))\nsatisfy(x[i] == v, v == 3)", "x == [0, 0, 0, 3], i == 3, v == 3"),
    ("costs = cp_array([5, 3, 8, 2])\ni = Var(range(4))\nc = Var(range(10))\nsatisfy(costs[i] == c, c >= 6)", "i == 2, c == 8"),
    ("x = VarArray(size=4, dom=range(5))\ni = Var(range(3))\ny = Var(range(5))\nsatisfy(x[i] + y == 7, x[i + 1] != 0)", "x == [0, 0, 3, 1], i == 2, y == 4"),
    ("m = VarArray(size=[3, 3], dom=range(5))\ni = Var(range(3))\nj = Var(range(3))\nsatisfy(m[i][j] == 4)", "i == 2, j == 2, m[2][2] == 4"),
])
def test_element_api_examples(run, solver, code, solution):
    # the examples of the API page: the solution given is a solution
    r = run(code + f"\nsatisfy({solution})\nprint('result', solve(solver={solver}).name)")
    assert r.ok and "result SAT" in r.lines, r.report()


def test_element_api_example_on_integers(run, solver):
    # the solution given in the second example of the API page is the only one
    r = run("costs = cp_array([5, 3, 8, 2])\ni = Var(range(4))\nc = Var(range(10))\nsatisfy(costs[i] == c, c >= 6)", solver=solver)
    assert_solutions(r, {(2, 8)})


@pytest.mark.parametrize("code, n", [
    ("x = VarArray(size=4, dom=range(3))\ni = Var(range(4))\nv = Var(range(3))\nsatisfy(x[i] == v)", 324),
    ("x = VarArray(size=4, dom=range(3))\ni = Var(range(4))\nsatisfy(x[i] == 1)", 108),
    ("x = cp_array([2, 1, 0, 1])\ni = Var(range(4))\nv = Var(range(3))\nsatisfy(x[i] == v)", 4),
    ("x = VarArray(size=[3, 2], dom=range(4))\ni = Var(range(3))\nj = Var(range(2))\nsatisfy(x[i][j] == 1)", 6144),
    ("x = cp_array([[2, 1], [0, 1], [3, 2]])\ni = Var(range(3))\nj = Var(range(2))\nv = Var(range(4))\nsatisfy(x[i][j] == v)", 6),
])
def test_element_examples_of_the_constraint_pages(run, solver, request, code, n):
    # the numbers of solutions given in the pages Element and ElementMatrix
    if "x[i][j] == 1" in code:
        bug_for(request, "COSOCO", COSOCO_MATRIX_CONSTANT)
    r = run(code, solver=solver)
    assert r.ok and r.status == "SAT" and len(r.solutions) == n == len(set(r.solutions)), r.report()


@pytest.mark.parametrize("variant", ["", "-variant=aux1", "-variant=aux2"])
def test_element_example_with_an_index_outside_the_list(run, solver, variant):
    # the model TestElementIdx1 of the page Element: x[y] with y in -1..9 (-force_element_index needed without variant)
    code = ("x = VarArray(size=10, dom=range(6))\ny = Var(dom=range(-1, 10))\nif not variant():\n    satisfy(x[y] == 2)\nelif variant('aux1'):\n"
            "    satisfy((aux := Var()) == y, x[aux] == 2)\nelif variant('aux2'):\n    aux = Var()\n    satisfy(aux == y, x[aux] == 2)\n"
            "satisfy(x[a] == a % 6 for a in range(10))\n")
    args = (variant,) if variant else ("-force_element_index",)
    check(run, solver, code, [[a % 6] for a in range(10)] + [range(-1, 10)], lambda *t: t[10] in (2, 8), args=args)


@pytest.mark.parametrize("code, expected", [(IDX2, {(0,), (1,), (3,)}), (IDX3, {(1,), (2,), (3,)})], ids=["TestElementIdx2", "TestElementIdx3"])
@pytest.mark.parametrize("variant", ["", "-variant=aux1", "-variant=aux2"])
def test_element_examples_in_a_conditional_structure(run, solver, request, code, expected, variant):
    # the models TestElementIdx2 and TestElementIdx3 of the page Element: an element in the part Then of If(), whose index can be outside
    # the list (-force_element_index needed without variant)
    r = run(code, solver=solver, args=(variant,) if variant else ("-force_element_index",))
    if variant:  # the variable y (or aux) is free when x does not satisfy the condition of If(), so a value of x can be given several times
        assert r.ok and r.status == "SAT" and set(r.solutions) == expected, r.report()
    else:
        assert_solutions(r, expected)


@pytest.mark.parametrize("code, domains, predicate", [
    (X3V + "satisfy(x[i] == v)", DX, lambda *t: xi(t) == t[4]),
    (X3V + "satisfy(x[i] < v)", DX, lambda *t: xi(t) < t[4]),
    (T4V + "satisfy(t[i] == v)", DT4V, lambda *t: ti(t) == t[1]),
    (MJK + "satisfy(m[j][k] == v)", DMJK, lambda *t: mjk(t) == t[8]),
    ("x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\nsatisfy(v in x)", [range(2)] * 4 + [range(3)], lambda *t: t[4] in t[:4]),
    ("x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\nsatisfy(v not in x)", [range(2)] * 4 + [range(3)], lambda *t: t[4] not in t[:4]),
])
def test_element_with_mini(run, solver, request, code, domains, predicate):
    if "m[j][k]" in code:
        bug_for(request, "CHOCO", CHOCO_MATRIX)
    if "v in x" in code:  # member is kept with -mini (#289)
        mark(request, solver, {"ACE": ACE_MEMBER, "CHOCO": CHOCO_MEMBER, "COSOCO": COSOCO_UNSUPPORTED_MEMBER})
    check(run, solver, code, domains, predicate, args=("-mini",))


def _text(element):
    return " ".join(element.text.split()) if element is not None and element.text else None


@pytest.mark.parametrize("constraint, expected", [
    ("x[i] == v", ("x[]", "i", "v", None)),
    ("x[i] == 2", ("x[]", "i", "2", None)),
    ("v == x[i]", ("x[]", "i", "v", None)),
    ("x[i] != 2", ("x[]", "i", None, "(ne,2)")),
    ("x[i] < v", ("x[]", "i", None, "(lt,v)")),
    ("x[i] in {1, 3}", ("x[]", "i", None, "(in,{1,3})")),
    ("x[i] not in range(1, 3)", ("x[]", "i", None, "(notin,1..2)")),
    ("x[1:][j] == v", ("x[1] x[2]", "j", "v", None)),
    ("x[::2][j] == v", ("x[0] x[2]", "j", "v", None)),
    ("t[i] == v", ("3 0 2", "i", "v", None)),
])
def test_xcsp3_element(run, constraint, expected):
    r = run(X3V + "j = Var(dom=range(2))\nt = cp_array([3, 0, 2])\n" + f"satisfy({constraint})")
    assert r.ok, r.report()
    c = r.xml.find("constraints/element")
    assert c is not None and len(r.xml.find("constraints")) == 1, r.report()
    assert (_text(c.find("list")), _text(c.find("index")), _text(c.find("value")), _text(c.find("condition"))) == expected, r.report()
    assert c.find("list").get("startIndex") is None and c.find("index").get("rank") is None, r.report()


@pytest.mark.parametrize("constraint, expected", [
    ("t[i] == 0", "in(i,set(1,3))"),
    ("t[i] < 2", "in(i,set(1,3))"),
    ("t[i] in {0, 2}", "in(i,set(1,2,3))"),
    ("t[i] not in range(1, 3)", "in(i,set(0,1,3))"),
    ("t[i].is_not_in({3})", "in(i,set(1,2,3))"),
    ("t[i] == 3", "eq(i,0)"),
    ("t[i] > 2", "eq(i,0)"),
])
def test_xcsp3_element_on_integers_with_an_integer(run, constraint, expected):
    # XCSP3-core requires a variable in the condition of an element on integers: the element is a unary constraint on the index (#294)
    r = run(T4V + f"satisfy({constraint})")
    assert r.ok and r.xml.find("constraints/element") is None and _text(r.xml.find("constraints/intension")) == expected, r.report()


def test_xcsp3_element_on_integers_with_an_integer_with_mini(run):
    # in the mini-tracks, 'in' is not a primitive form of intension: a unary table is posted
    r = run(T4V + "satisfy(t[i] < 2)", args=("-mini",))
    assert r.ok and r.xml.find("constraints/element") is None, r.report()
    c = r.xml.find("constraints/extension")
    assert c is not None and (_text(c.find("list")), _text(c.find("supports"))) == ("i", "1 3"), r.report()


@pytest.mark.parametrize("constraint, expected", [
    ("m[j][k] == v", ("m[][]", "j k", "v")),
    ("m[j, k] == 1", ("m[][]", "j k", "1")),
    ("t[j][k] == v", ("(1,2,3)(4,5,6)", "j k", "v")),
])
def test_xcsp3_element_on_a_matrix(run, constraint, expected):
    r = run(MJK + "t = cp_array([[1, 2, 3], [4, 5, 6]])\n" + f"satisfy({constraint})")
    assert r.ok, r.report()
    c = r.xml.find("constraints/element")
    assert c is not None and (_text(c.find("matrix")), _text(c.find("index")), _text(c.find("value"))) == expected, r.report()


@pytest.mark.parametrize("constraint, expected", [
    ("m[j][0] == v", "m[0][0] m[1][0]"),
    ("m[1][k] == v", "m[1][]"),
    ("m[:, 2][j] == v", "m[0][2] m[1][2]"),
])
def test_xcsp3_element_on_a_row_or_a_column(run, constraint, expected):
    r = run(MJK + f"satisfy({constraint})")
    assert r.ok, r.report()
    c = r.xml.find("constraints/element")
    assert c is not None and _text(c.find("list")) == expected and c.find("matrix") is None, r.report()


@pytest.mark.parametrize("constraint, expected", [
    ("v in x[:1]", "eq(v,x[0])"),
    ("v not in [x[0]]", "ne(v,x[0])"),
    ("(v in x[:1]) | (x[1] == 0)", "or(eq(x[1],0),eq(v,x[0]))"),
    ("imply(v == 0, belong(v, [x[0]]))", "imp(eq(v,0),eq(v,x[0]))"),
])
def test_xcsp3_element_member_of_a_single_variable(run, constraint, expected):
    # a set of a single variable (or value) in an intension gives eq (or ne)
    r = run("x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\n" + f"satisfy({constraint})")
    assert r.ok and _text(r.xml.find("constraints/intension")) == expected, r.report()


def test_xcsp3_element_member(run):
    # v in x (x having at least 4 variables) gives an element without index
    r = run("x = VarArray(size=4, dom=range(2))\nv = Var(dom=range(3))\nsatisfy(v in x)")
    assert r.ok, r.report()
    c = r.xml.find("constraints/element")
    assert c is not None and (_text(c.find("list")), c.find("index"), _text(c.find("value"))) == ("x[]", None, "v"), r.report()


def test_xcsp3_element_with_an_expression_as_index(run):
    r = run("x = VarArray(size=3, dom=range(3))\nj = Var(dom=range(2))\nsatisfy(x[j + 1] == 2)")
    assert r.ok, r.report()
    c = r.xml.find("constraints/element")
    assert c is not None and _text(c.find("index")) == "aux_gb[0]", r.report()


def test_xcsp3_element_in_a_group(run):
    r = run("x = VarArray(size=3, dom=range(3))\ny = VarArray(size=3, dom=range(3))\nsatisfy(y[x[a]] == a for a in range(3))")
    assert r.ok, r.report()
    assert r.xml.find("constraints/group/element") is not None and len(r.xml.findall("constraints/group/args")) == 3, r.report()


@pytest.mark.parametrize("constraint", ["~(x[i] in {1, 3})", "~(v in x)"])
def test_element_negated_with_in(run, constraint):
    # ~ cannot be applied to an expression with 'in' (evaluated as a Boolean by Python): 'not in' must be used instead
    r = run(X3V + f"satisfy({constraint})")
    assert not r.ok and "write 'not in' instead" in r.stdout, r.report()
