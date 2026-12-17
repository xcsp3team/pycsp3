import copy
import hashlib
import marshal
from collections import OrderedDict, namedtuple
from itertools import permutations, combinations

from pycsp3 import functions
from pycsp3.classes import main
from pycsp3.classes.auxiliary.conditions import Condition, ConditionValue, ConditionInterval, ConditionSet, ConditionNode, inside
from pycsp3.classes.auxiliary.enums import TypeVar, TypeCtr, TypeCtrArg, TypeXML, TypeAnn, TypeConditionOperator, TypeOrderedOperator, TypeRank
from pycsp3.classes.auxiliary.tables import to_ordinary_table, to_reified_ordinary_table
from pycsp3.classes.entities import EVarArray, ECtr, EMetaCtr
from pycsp3.classes.main.variables import Domain, Variable, VariableInteger
from pycsp3.classes.nodes import TypeNode, Node
from pycsp3.dashboard import options
from pycsp3.tools import curser
from pycsp3.tools.utilities import ANY, is_1d_list, matrix_to_string, integers_to_string, table_to_string, flatten, is_matrix, is_2d_list, error, error_if, \
    warning, is_windows, possible_range


class Parameter:
    """
    The class used for representing parameters (tokens of the form %i or %...) when handling constraint templates.
    It is used when parsing XCSP3 instances.
    """

    def __init__(self, number):
        assert isinstance(number, int) and number >= -1  # We have -1 for %..., 0 for %0, 1 for %1, and so on
        self.number = number

    def __str__(self):
        return "%" + ("..." if self.number == -1 else str(self.number))


class Diffs:
    """
      Objects of this class are used to record the differences between two (or more) close constraints.
      This allows us to build groups in an automatic way.
    """

    fusion = None  # the current Diffs object memorizing the arguments that differ between two (or more) constraints

    @staticmethod
    def reset():
        Diffs.fusion = None

    def __init__(self, records=[]):
        self.argument_names = [name for (name, flag) in records]
        self.argument_flags = [flag for (name, flag) in records]

    def merge(self):
        if Diffs.fusion is None:
            Diffs.fusion = self  # this is the first time such an object is built (since the last reset); we simply record it
        else:  # the recorded object (fusion) and the last built one are compatible (we know that at time of calling); so, we simply update flags
            for i, name in enumerate(self.argument_names):
                index = Diffs.fusion.argument_names.index(name)  # note that self.argument_names must be included in Diffs.fusion.argument_names
                Diffs.fusion.argument_flags[index] |= self.argument_flags[i]
                # for i in range(len(Diffs.fusion.argument_flags)): Diffs.fusion.argument_flags[i] |= self.argument_flags[i]


class ConstraintArgument:
    def __init__(self, name, content, attributes=None, content_compressible=True, content_ordered=False, lifted=False, adhoc=False, variables=None):
        assert adhoc or isinstance(name, (TypeCtrArg, TypeXML, TypeAnn, main.annotations.TypeAnnArg)), str(name) + " " + str(type(name))
        self.name = name  # name of the argument
        self.attributes = [] if attributes is None else attributes  # list of pairs (key, value) representing the attributes
        self.content_original = content
        self.content = content  # content of the argument (might be compressed later)
        self.content_compressible = content_compressible  # indicates if we can try to make the content more compact
        self.content_ordered = content_ordered  # indicates if the content must be kept as it is (order is important)
        self.lifted = lifted  # indicates if the constraint is lifted to several lists (or sets); see specifications
        self.variables = variables  # the variables (possibly in lists) of a content written as a string (matrix, tuples, literals)

    def __eq__(self, other):  # must be called in protection mode (see in functions.py the function protect())
        if not isinstance(other, ConstraintArgument) or self.name != other.name or len(self.attributes) > 0 or len(other.attributes) > 0:
            return False  # attributes not currently completely taken into account
        if self.name != TypeCtrArg.MATRIX and self.content_compressible != other.content_compressible:  # because for matrix, the argument may be a list
            return False
        if self.content_ordered != other.content_ordered or self.lifted != other.lifted:
            return False
        return curser.OpOverrider.eq_protected(self.content, other.content)

        # #print(type(self.content),type(other.content))
        # if isinstance(self.content, list):  #
        #     return list.__eq__(self.content, other.content)
        # #if isinstance(self.content, (EMetaCtr, Variable, Node)):
        # #    return object.__eq__(self.content, other.content)
        # return object.__eq__(self.content, other.content)
        # return self.content == other.content

    def __str__(self):
        content = "[" + ", ".join(str(v) for v in self.content) + "]" if isinstance(self.content, list) else self.content
        return str(self.name) + ":" + str(content)


class Constraint:
    def __init__(self, name):
        self.name = name
        self.attributes = []
        self.arguments = OrderedDict()  # arguments of the constraint (such as list, supports, condition, ...)
        self.n_parameters = 0  # used when building abstract forms of constraints (e.g., in groups for %0 %1 %2 ...)

    def __eq__(self, other):  # must be called in protection mode (see in functions.py the function protect())
        if not isinstance(other, Constraint) or self.name != other.name or len(self.attributes) > 0 or len(other.attributes) > 0:
            return False  # attributes not currently completely taken into account
        if self.n_parameters > 0 or other.n_parameters > 0:
            return False
        return self.arguments == other.arguments

    def equal_except_condition(self, other):
        if not isinstance(other, Constraint) or self.name != other.name or len(self.attributes) > 0 or len(other.attributes) > 0:
            return False  # attributes not currently completely taken into account
        if self.n_parameters > 0 or other.n_parameters > 0:
            return False
        return [v for v in self.arguments.items() if str(v[0]) != "condition"] == [v for v in other.arguments.items() if str(v[0]) != "condition"]

    def copy(self):
        # a copy whose arguments can be replaced without modifying the constraint, which can be posted directly or used elsewhere (#306)
        c = object.__new__(type(self))
        c.__dict__.update(self.__dict__)
        c.attributes = list(self.attributes)
        c.arguments = OrderedDict(self.arguments)
        return c

    def arg(self, name, content, *, attributes=None, content_compressible=True, content_ordered=False, lifted=False, adhoc=False, variables=None):
        self.arguments[name] = ConstraintArgument(name, content, attributes, content_compressible, content_ordered, lifted, adhoc, variables)
        return self

    def set_condition(self, operator, right_operand):
        return self.arg(TypeCtrArg.CONDITION, Condition.build_condition((operator, right_operand)))

    def set_value(self, new_value):
        return self.arg(TypeCtrArg.VALUE, new_value)

    def similar_structure(self, other):
        if type(self) is not type(other) or self.attributes != other.attributes:
            return False
        args1, args2 = list(self.arguments.values()), list(other.arguments.values())
        if len(args1) != len(args2):
            return False
        if any(args1[i].name != args2[i].name or args1[i].attributes != args2[i].attributes or args1[i].lifted != args2[i].lifted for i in range(len(args1))):
            return False
        return any(type(args1[i].content) is type(args2[i].content) for i in range(len(args1)))

    def close_to(self, other):
        if not self.similar_structure(other):
            return False
        args1, args2 = list(self.arguments.values()), list(other.arguments.values())
        records = []
        for i in range(len(args1)):
            if str(args1[i].content) != str(args2[i].content):
                if args1[i].name == TypeCtrArg.MATRIX:  # TODO making a more specific test?
                    return False
                if args1[i].name == TypeCtrArg.CONDITION and args1[i].content.operator != args2[i].content.operator:
                    return False  # the operators are different in the two conditions
                b = hasattr(args1[i].content, '__len__') and hasattr(args2[i].content, '__len__') and len(args1[i].content) != len(args2[i].content)
                records.append((args1[i].name, b))
        if len(records) > 2:
            return False  # too many differences
        if len(records) == 0:
            return False  # or None
        diffs = Diffs(records)
        if Diffs.fusion and not all(
                name in Diffs.fusion.argument_names for name in diffs.argument_names):  # diffs.argument_names != Diffs.fusion.argument_names:
            return False  # because arguments are not the same (so it is not possible to make a unique abstraction)
        if len([flag for flag in diffs.argument_flags if flag]) > 1:
            return False  # two arguments of different size cannot be currently abstracted
        return diffs

    def parameter_form(self, p):
        length = len(p) if isinstance(p, list) else 1
        self.n_parameters += length
        return " ".join("%" + str(v + self.n_parameters - length) for v in range(length))

    def __str__(self):
        items = list(self.arguments.items())
        condition = None  # items[-1][1].content.infix_string() if items[-1][0] == TypeCtrArg.CONDITION else None
        s_attributes = " ".join(str(t.name) + ": " + str(v) for (t, v) in self.attributes if t is not TypeCtrArg.TYPE)
        s_arguments = ", ".join(str(v) for k, v in (items if condition is None else items[:-1]) if v and v.content is not None)
        body = ("[" + s_attributes + "]" if len(s_attributes) > 0 else "") + "(" + s_arguments + ")"
        if len(self.attributes) > 0 and self.attributes[0][0] is TypeCtrArg.TYPE:  # objective
            s = str(self.name) + "(" + str(self.attributes[0][1]) + body + ")"
        else:
            s = str(self.name) + body
        return s if condition is None else s + " " + str(condition)


class ConstraintUnmergeable(Constraint):
    def __init__(self, name):
        super().__init__(name)

    def close_to(self, other):
        return False


class ConstraintWithCondition(Constraint):
    def __init__(self, name):
        super().__init__(name)

    def min_possible_value(self):
        pass

    def max_possible_value(self):
        pass


''' Generic Constraints '''


class ConstraintIntension(Constraint):
    def __init__(self, tree):
        super().__init__(TypeCtr.INTENSION)
        self.arg(TypeCtrArg.FUNCTION, tree.canonization(strong=False))

    def abstract_tree(self):
        return self.arguments[TypeCtrArg.FUNCTION].content.abstract_tree()

    def abstract_values(self):
        return self.arguments[TypeCtrArg.FUNCTION].content.abstract_values()

    def close_to(self, other):
        if not self.similar_structure(other):
            return False
        return Diffs() if self.abstract_tree() == other.abstract_tree() else False


def _table_key(table):
    """
    Returns the key of the specified table (a tuple) in the caches of ConstraintExtension. The hash code of the table is not used,
    because two different tables may have the same hash code (in Python, hash(-1) == hash(-2)), and the table itself is not used either,
    because the caches would then keep all tables (which is costly with many large tables). So, the key is a digest (blake2b, 128 bits)
    of the serialization of the table, for which a collision is practically impossible. If the table cannot be serialized
    (e.g., it contains ranges or conditions), the table itself is the key.
    The table must be hashable (its hash code is computed before, see _key_of()).
    """
    try:
        return hashlib.blake2b(marshal.dumps(table, 2), digest_size=16).digest()  # version 2 of marshal: no references, so the same bytes for the same table
    except ValueError:  # an element of the table cannot be serialized
        return table


class ConstraintExtension(Constraint):
    cache = dict()
    cache_for_knowing_if_hybrid = dict()

    @staticmethod
    def convert_hybrid_to_ordinary(scope, table):
        for i, t in enumerate(table):
            tpl = None
            for j, v in enumerate(t):
                if isinstance(v, int) or v == ANY:
                    if tpl:
                        tpl.append(v)
                else:
                    if isinstance(v, range):
                        if not tpl:
                            tpl = list(t[:j])
                        tpl.append(ConditionInterval(TypeConditionOperator.IN, v.start, v.stop - 1))
                    elif isinstance(v, (tuple, list, set, frozenset)):
                        assert all(isinstance(w, (int, range)) for w in v)
                        if not tpl:
                            tpl = list(t[:j])
                        values = {u for w in v for u in ([w] if isinstance(w, int) else list(w))}
                        tpl.append(ConditionSet(TypeConditionOperator.IN, values))  # set(v)))
                    else:
                        assert isinstance(v, Condition), "An element of this table should not be of type: " + str(type(v))
                        if tpl:
                            tpl.append(v)
            if tpl:
                table[i] = tuple(tpl)
        return sorted(list(to_ordinary_table(table, [x.dom for x in scope], possibly_starred=True)))

    @staticmethod
    def remove_redundant_tuples(table):
        tbl = None
        for i in range(len(table) - 1):
            if table[i] != table[i + 1]:
                if tbl:
                    tbl.append(table[i])
            else:
                if not tbl:
                    tbl = table[:i]
        if tbl:
            tbl.append(table[-1])
            table = tbl
        return table

    @staticmethod
    def restrictions_in_cycle(t):  # returns True if some restrictions of the tuple t refer to columns in a cycle (e.g., (ne(col(1)), ne(col(2)), ne(col(0))))
        successors = {i: v.columns() for i, v in enumerate(t) if isinstance(v, ConditionNode)}
        state = dict()  # 1 for a column being visited, 2 for a column from which no cycle is reachable

        def cycle_from(i):
            state[i] = 1
            if any(state.get(j) == 1 or (j not in state and cycle_from(j)) for j in successors.get(i, [])):
                return True
            state[i] = 2
            return False

        return any(i not in state and cycle_from(i) for i in successors)

    _last_key = None  # the last table object whose key was computed, with its hash code and its key

    @staticmethod
    def _key_of(table, keep_hybrid):
        # the digest (costly) is computed once for a table object given again (e.g., the same list T for several constraints x in T),
        # the hash code (cheap) checking that the table has not been modified in the meantime; only this table object is kept
        t = tuple(table) + (keep_hybrid,)  # if ever we change the value of keep_hybrid
        hc = hash(t)  # raises TypeError if the table is not hashable
        last = ConstraintExtension._last_key
        if last is not None and last[0] is table and last[1] == hc:
            return last[2]
        key = _table_key(t)
        ConstraintExtension._last_key = (table, hc, key)
        return key

    def process_table(self, scope, table):
        if len(table) == 0:
            return ""  # an empty table (the element is written, with no tuple)
        # we compute the key of the table in the caches (a digest of the table, and not its hash code, which may be shared by different tables)
        try:
            h = ConstraintExtension._key_of(table, self.keep_hybrid)
        except TypeError:
            for i, t in enumerate(table):
                if any(isinstance(v, (list, set, frozenset)) for v in t):
                    table[i] = tuple(tuple(v) if isinstance(v, (list, set, frozenset)) else v for v in t)
            h = ConstraintExtension._key_of(table, self.keep_hybrid)
        if len(scope) == 1:  # if arity 1
            if h not in ConstraintExtension.cache:
                table.sort()
                recordable_ordinary = len(table) < 2_000 and table[-1] != ANY
                table_s = integers_to_string(table) if isinstance(table[0], int) else " ".join(v for v in table)
                ConstraintExtension.cache[h] = (table if recordable_ordinary else None, table_s)
            table_ordinary_cache, table_s_cache = ConstraintExtension.cache[h]
            self.original_small_ordinary_table = table_ordinary_cache
            return table_s_cache

        possible_parallelism = not options.safe and not is_windows()
        if options.safe_tables:
            hybrid = 0  # we assume that the tables are ordinary/starred
        else:
            integer = tuple(isinstance(x, VariableInteger) for x in scope)
            key = (h, integer)  # the types of the values are checked with respect to the types of the variables, while looking for hybrid restrictions
            if key in ConstraintExtension.cache_for_knowing_if_hybrid:
                hybrid = ConstraintExtension.cache_for_knowing_if_hybrid[key]
            else:
                # the kind of table and the types of the values are determined from the set of the types of the values (a single pass),
                # the values being traversed again only for reporting a value whose type is not the one of its variable
                types = {type(v) for t in table for v in t}
                error_if(any(issubclass(tp, Node) for tp in types), "Bad form")
                hybrid = 2 if any(issubclass(tp, ConditionNode) for tp in types) \
                    else 1 if any(not issubclass(tp, (int, str)) and tp is not type(ANY) for tp in types) else 0
                has_str, has_int = any(issubclass(tp, str) for tp in types), any(issubclass(tp, int) for tp in types)
                if (has_str and any(integer)) or (has_int and not all(integer)):  # a value may be of a type that is not the one of its variable
                    for t in table:
                        for j, v in enumerate(t):
                            if isinstance(v, (int, str)) and isinstance(v, str) == integer[j]:
                                error("The value " + repr(v) + " of the tuple " + str(t) + " is " + ("a symbol" if integer[j] else "an integer")
                                      + ", which is not possible for the " + ("integer" if integer[j] else "symbolic") + " variable " + str(scope[j]))
                ConstraintExtension.cache_for_knowing_if_hybrid[key] = hybrid

        if hybrid == 0:  # if not hybrid
            if not self.restrict_table_wrt_domains:
                if h not in ConstraintExtension.cache:  # we can directly use caching here (without paying attention to domains)
                    table.sort()
                    if not options.safe_tables:
                        table = ConstraintExtension.remove_redundant_tuples(table)
                    recordable_ordinary = len(table) < 2_000 and all(isinstance(v, int) for t in table for v in t)
                    ConstraintExtension.cache[h] = (table if recordable_ordinary else None, table_to_string(table, parallel=possible_parallelism))
                table_ordinary_cache, table_s_cache = ConstraintExtension.cache[h]
                self.original_small_ordinary_table = table_ordinary_cache
                return table_s_cache
            else:
                domains = [x.dom for x in scope]
                if h in ConstraintExtension.cache:  # we need to be careful about domains when caching here
                    table_ordinary_cache, domains_cache, table_s_cache = ConstraintExtension.cache[h]
                    if domains == domains_cache:
                        self.original_small_ordinary_table = table_ordinary_cache
                        return table_s_cache
                table.sort()
                recordable_ordinary = len(table) < 2_000 and all(isinstance(v, int) for t in table for v in t)
                table_s = table_to_string(table, restricting_domains=domains, parallel=possible_parallelism)
                ConstraintExtension.cache[h] = (table if recordable_ordinary else None, domains, table_s)
                self.original_small_ordinary_table = table if recordable_ordinary else None
                return table_s
        else:  # it is hybrid (level 1 or 2)
            if self.keep_hybrid:  # currently, no restriction of tables (wrt domains) in that case
                self.attributes.append((TypeXML.TYPE, "hybrid-" + str(hybrid)))
                if h not in ConstraintExtension.cache:
                    t = next((t for t in table if ConstraintExtension.restrictions_in_cycle(t)), None) if hybrid == 2 else None
                    if t is not None:
                        warning("The restrictions of the tuple " + table_to_string([t]) + " of a hybrid table refer to columns in a cycle, which is not handled"
                                + " by the solvers (without the option -keep_hybrid, the table is converted into an ordinary table)", "hybrid_table_cycle")
                    table = ConstraintExtension.remove_redundant_tuples(table)
                    ConstraintExtension.cache[h] = table_to_string(table, parallel=possible_parallelism)
                return ConstraintExtension.cache[h]
            else:
                domains = [x.dom for x in scope]
                if h in ConstraintExtension.cache:  # we need to be careful about domains when caching here
                    domains_cache, table_s_cache = ConstraintExtension.cache[h]
                    if domains == domains_cache:
                        return table_s_cache
                table = ConstraintExtension.convert_hybrid_to_ordinary(scope, table)
                table = ConstraintExtension.remove_redundant_tuples(table)
                table_s = table_to_string(table, restricting_domains=domains if self.restrict_table_wrt_domains else None, parallel=possible_parallelism)
                ConstraintExtension.cache[h] = (domains, table_s)
                return table_s

    def __init__(self, scope, table, positive=True, keep_hybrid=False, restrict_table_wrt_domains=False):
        super().__init__(TypeCtr.EXTENSION)
        self.keep_hybrid = keep_hybrid
        self.restrict_table_wrt_domains = restrict_table_wrt_domains
        self.original_small_ordinary_table = None  # to be recorded for possible reification use later
        assert is_1d_list(scope, Variable)
        assert len(table) == 0 or (len(scope) == 1 and (is_1d_list(table, int) or is_1d_list(table, str))) or (len(scope) > 1 and len(scope) == len(table[0]))
        self.arg(TypeCtrArg.LIST, scope, content_ordered=True)
        self.arg(TypeCtrArg.SUPPORTS if positive else TypeCtrArg.CONFLICTS, self.process_table(scope, table), content_compressible=False)

    def close_to(self, other):
        if not self.similar_structure(other):
            return False
        if len(self.arguments[TypeCtrArg.LIST].content) != len(other.arguments[TypeCtrArg.LIST].content):
            return False
        if TypeCtrArg.SUPPORTS in self.arguments and self.arguments[TypeCtrArg.SUPPORTS].content != other.arguments[TypeCtrArg.SUPPORTS].content:
            return False
        if TypeCtrArg.CONFLICTS in self.arguments and self.arguments[TypeCtrArg.CONFLICTS].content != other.arguments[TypeCtrArg.CONFLICTS].content:
            return False
        return Diffs([(TypeCtrArg.LIST, False)])


''' Constraints defined from languages'''


class ConstraintRegular(Constraint):
    def __init__(self, lst, automaton):
        super().__init__(TypeCtr.REGULAR)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.TRANSITIONS, automaton.transitions_to_string(lst))
        self.arg(TypeCtrArg.START, automaton.start)
        self.arg(TypeCtrArg.FINAL, automaton.final)

    def close_to(self, other):
        diffs = super().close_to(other)
        return False if not diffs or TypeCtrArg.TRANSITIONS in diffs.argument_names else diffs


class ConstraintMdd(Constraint):
    def __init__(self, lst, mdd):
        super().__init__(TypeCtr.MDD)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        # the transitions are written from the root, without transition leaving a node before it is reached (see MDD)
        self.arg(TypeCtrArg.TRANSITIONS, mdd.transitions_to_string(lst))


''' Comparison-based Constraints '''


class ConstraintAllDifferent(Constraint):
    def __init__(self, lst, excepting):
        super().__init__(TypeCtr.ALL_DIFFERENT)
        self.arg(TypeCtrArg.LIST, lst)
        self.arg(TypeCtrArg.EXCEPT, excepting)


class ConstraintAllDifferentList(ConstraintUnmergeable):
    def __init__(self, lst, excepting):
        super().__init__(TypeCtr.ALL_DIFFERENT)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True, lifted=True)
        if excepting is not None:
            if isinstance(excepting[0], (tuple, list)):
                s = "".join("(" + ",".join(str(v) for v in t) + ")" for t in excepting)
            else:
                s = "(" + ",".join(str(v) for v in excepting) + ")"
            self.arg(TypeCtrArg.EXCEPT, s)  # if excepting else excepting)


def _is_compressible_matrix(m):
    """
    Returns True if the specified matrix (a list of rows of variables) may be written in a compact form (such as x[][]): its variables
    must belong to the same two-dimensional array, each row (or each column) corresponding to a distinct value of one of the two indexes
    (the order of rows and columns does not matter for allDifferent-matrix). Otherwise, for example for a matrix built from the variables
    of a one-dimensional array, the compact form of the variables would not be a matrix.
    """
    variables = [x for row in m for x in row]
    if any(x.indexes is None or len(x.indexes) != 2 or x.prefix != variables[0].prefix for x in variables):
        return False
    return any(all(len({x.indexes[d] for x in row}) == 1 for row in m) and len({row[0].indexes[d] for row in m}) == len(m) for d in (0, 1))


class ConstraintAllDifferentMatrix(ConstraintUnmergeable):
    def __init__(self, lst, excepting):
        super().__init__(TypeCtr.ALL_DIFFERENT)
        self.arg(TypeCtrArg.MATRIX, matrix_to_string(lst), content_compressible=lst if _is_compressible_matrix(lst) else False,
                 variables=lst)
        self.arg(TypeCtrArg.EXCEPT, excepting)


class ConstraintAllEqual(Constraint):
    def __init__(self, lst, excepting):
        super().__init__(TypeCtr.ALL_EQUAL)
        self.arg(TypeCtrArg.LIST, lst)
        self.arg(TypeCtrArg.EXCEPT, excepting)


class ConstraintAllEqualList(ConstraintUnmergeable):
    def __init__(self, lst, excepting):
        super().__init__(TypeCtr.ALL_EQUAL)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True, lifted=True)
        # excepting is None, or a list of tuples
        self.arg(TypeCtrArg.EXCEPT, "".join("(" + ",".join(str(v) for v in t) + ")" for t in excepting) if excepting else excepting)


class ConstraintOrdered(Constraint):
    def __init__(self, lst, operator, lengths):
        super().__init__(TypeCtr.ORDERED)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.LENGTHS, lengths, content_ordered=True)
        self.arg(TypeCtrArg.OPERATOR, operator)

    def to_list(self):
        lst = self.arguments[TypeCtrArg.LIST].content_original
        lengths = self.arguments[TypeCtrArg.LENGTHS].content_original if TypeCtrArg.LENGTHS in self.arguments else None
        r = len(lst) - 1
        assert lengths is None or len(lengths) == r
        operator = self.arguments[TypeCtrArg.OPERATOR].content_original
        lefts = [lst[i] if lengths is None else lst[i] + lengths[i] for i in range(r)]
        if operator is TypeOrderedOperator.INCREASING:
            return [lefts[i] <= lst[i + 1] for i in range(r)]
        if operator is TypeOrderedOperator.DECREASING:
            return [lefts[i] >= lst[i + 1] for i in range(r)]
        if operator is TypeOrderedOperator.STRICTLY_INCREASING:
            return [lefts[i] < lst[i + 1] for i in range(r)]
        assert operator is TypeOrderedOperator.STRICTLY_DECREASING
        return [lefts[i] > lst[i + 1] for i in range(r)]

    def to_intension(self):
        return functions.conjunction(self.to_list())


def _lex_decomposition(lists, operator):
    """
    Returns a list of nodes, one for each pair of consecutive lists, capturing their lexicographic ordering according to the operator.
    The disjunctive decomposition (Frisch et al., Propagation algorithms for lexicographic ordering constraints, Artificial Intelligence 170, 2006)
    is written in a nested form (of linear size): for X <=lex Y, X0 < Y0 or (X0 = Y0 and (X1 < Y1 or (X1 = Y1 and ... Xn-1 <= Yn-1))).
    """
    increasing = operator in (TypeOrderedOperator.INCREASING, TypeOrderedOperator.STRICTLY_INCREASING)
    strictly = operator in (TypeOrderedOperator.STRICTLY_INCREASING, TypeOrderedOperator.STRICTLY_DECREASING)
    before = (lambda a, b: a < b) if increasing else (lambda a, b: a > b)
    last = before if strictly else (lambda a, b: a <= b) if increasing else (lambda a, b: a >= b)

    def pair(xs, ys):
        node = last(xs[-1], ys[-1])
        for i in range(len(xs) - 2, -1, -1):
            node = before(xs[i], ys[i]) | ((xs[i] == ys[i]) & node)
        return node

    return [pair(lists[i], lists[i + 1]) for i in range(len(lists) - 1)]


class ConstraintLex(ConstraintUnmergeable):
    def __init__(self, lst, operator):
        super().__init__(TypeCtr.LEX)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True, lifted=True)
        self.arg(TypeCtrArg.OPERATOR, operator)
        self._lists, self._operator = lst, operator  # kept for the decomposition

    def to_list(self):
        return _lex_decomposition(self._lists, self._operator)

    def to_intension(self):
        return functions.conjunction(self.to_list())


class ConstraintLexMatrix(ConstraintUnmergeable):
    def __init__(self, lst, operator):
        super().__init__(TypeCtr.LEX)
        self.arg(TypeCtrArg.MATRIX, matrix_to_string(lst), content_compressible=lst, variables=lst)
        self.arg(TypeCtrArg.OPERATOR, operator)
        self._lists, self._operator = lst, operator  # kept for the decomposition

    def to_list(self):  # both the rows and the columns are ordered
        return _lex_decomposition(self._lists, self._operator) + _lex_decomposition([list(col) for col in zip(*self._lists)], self._operator)

    def to_intension(self):
        return functions.conjunction(self.to_list())


class ConstraintDisjoint(ConstraintUnmergeable):
    def __init__(self, lst):
        super().__init__(TypeCtr.DISJOINT)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True, lifted=True)


class ConstraintPrecedence(Constraint):
    def __init__(self, lst, *, values=None, covered=False):
        super().__init__(TypeCtr.PRECEDENCE)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        assert covered is False or values is not None
        if values is not None:
            self.arg(TypeCtrArg.VALUES, values, attributes=[(TypeCtrArg.COVERED, "true")] if covered else [], content_ordered=True)
        self._lst, self._values, self._covered = lst, values, covered  # kept for the decomposition

    def to_list(self):
        """
        Returns the nodes of a decomposition of linear size, adapted from the encoding of Walsh (Symmetry breaking using value precedence, ECAI 2006,
        Section 4): y[i] is the greatest rank (from 1) in values of the values assigned to the variables before the ith one, and r[i] is the rank of the
        value of the ith variable (0 if not in values), each variable being assigned the value of rank at most y[i] + 1; y[i] and r[i] are
        auxiliary variables defined functionally (so that the decomposition can be used in any logical expression).
        """
        values = self._values if self._values is not None else sorted({v for x in self._lst for v in x.dom.all_values()})
        m, nodes, y, y_ranks = len(values), [], 0, {0}
        for i, x in enumerate(self._lst):
            dom = set(x.dom.all_values())
            ranks = [k + 1 for k, v in enumerate(values) if v in dom]
            if len(ranks) == 0:
                continue  # the rank is 0
            terms = [(x == values[k - 1]) * k for k in ranks]
            rank = auxiliary().replace_node(terms[0] if len(terms) == 1 else Node.build(TypeNode.ADD, *terms), values=[0] + ranks)
            nodes.append(rank <= y + 1)
            if i < len(self._lst) - 1 or self._covered:
                y_ranks |= set(ranks)
                y = rank if isinstance(y, int) else auxiliary().replace_node(Node.build(TypeNode.MAX, y, rank), values=sorted(y_ranks))
        if self._covered:
            nodes.append(y == m)
        return nodes

    def to_intension(self):
        return functions.conjunction(self.to_list())


# class ConstraintSubsetAllDifferent(ConstraintUnmergeable):
#     def __init__(self, subsets):
#         super().__init__(TypeCtr.SUBSET_ALL_DIFFERENT)
#         self.arg(TypeCtrArg.SUBSETS, subsets, lifted=True)


''' Counting and Summing Constraints '''


class ConstraintSum(ConstraintWithCondition):
    def __init__(self, lst, coefficients, condition):
        error_if(len(lst) == 0, "A constraint Sum is posted with a list containing no variable")
        super().__init__(TypeCtr.SUM)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        if coefficients is not None and any(not isinstance(v, int) or v != 1 for v in coefficients):
            self.arg(TypeCtrArg.COEFFS, coefficients, content_ordered=True)
        self.arg(TypeCtrArg.CONDITION, condition)
        # if len(lst) > 0 and isinstance(lst[0], Variable) and is_1d_list(coefficients, int):
        #     print("hhhh", lst, coefficients)
        #     for va in Variable.arrays:
        #         print(va)

    @staticmethod
    def _min_or_max_term_value(x, c, is_min):
        if isinstance(x, Variable):
            x_min, x_max = x.dom.smallest_value(), x.dom.greatest_value()
        else:
            assert isinstance(x, Node)
            values = x.possible_values()
            x_min, x_max = values[0], values[-1]
        if isinstance(c, int):
            return min(x_min * c, x_max * c) if is_min else max(x_min * c, x_max * c)
        if isinstance(c, Variable):
            c_min, c_max = c.dom.smallest_value(), c.dom.greatest_value()
        else:
            assert isinstance(c, Node)
            values = c.possible_values()
            c_min, c_max = values[0], values[-1]
        return min(x_min * c_min, x_min * c_max, x_max * c_min, x_max * c_max) if is_min else max(x_min * c_min, x_min * c_max, x_max * c_min, x_max * c_max)

    def min_possible_value(self):
        vs = self.arguments[TypeCtrArg.LIST].content
        cs = self.arguments[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in self.arguments else None
        if cs is None:
            return sum(x.dom.smallest_value() if isinstance(x, Variable) else x.possible_values()[0] for x in vs)
        assert len(vs) == len(cs)
        return sum(ConstraintSum._min_or_max_term_value(x, cs[i], True) for i, x in enumerate(vs))

    def max_possible_value(self):
        vs = self.arguments[TypeCtrArg.LIST].content
        cs = self.arguments[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in self.arguments else None
        if cs is None:
            return sum(x.dom.greatest_value() if isinstance(x, Variable) else x.possible_values()[-1] for x in vs)
        assert len(vs) == len(cs)
        return sum(ConstraintSum._min_or_max_term_value(x, cs[i], False) for i, x in enumerate(vs))

    def copy(self):
        # a copy whose terms and coefficients can also be extended (see add()) without modifying the sum (#307)
        c = super().copy()
        for name in (TypeCtrArg.LIST, TypeCtrArg.COEFFS):
            if name in c.arguments:
                arg = c.arguments[name] = copy.copy(c.arguments[name])
                arg.content = arg.content_original = list(arg.content)
        return c

    def set_coeffs(self, coefficients):
        # the condition is put back after the coefficients (the order of the elements of <sum> in XCSP3)
        condition = self.arguments.pop(TypeCtrArg.CONDITION, None)
        self.arg(TypeCtrArg.COEFFS, coefficients, content_ordered=True)
        if condition is not None:
            self.arguments[TypeCtrArg.CONDITION] = condition
        return self

    def revert_coeffs(self):
        if TypeCtrArg.COEFFS in self.arguments:
            self.arguments[TypeCtrArg.COEFFS].content = [-v for v in self.arguments[TypeCtrArg.COEFFS].content]
        else:
            self.set_coeffs([-1 for _ in self.arguments[TypeCtrArg.LIST].content])
        return self

    def add(self, term):
        if isinstance(term, int):
            term = auxiliary().replace_int(term)
        elif isinstance(term, (PartialConstraint, ECtr)):
            term = auxiliary().replace_partial_constraint_and_constraint_with_condition_and_possibly_node(term)
        assert isinstance(term, (Variable, Node))
        if isinstance(term, Node) and term.type == TypeNode.NEG:
            if TypeCtrArg.COEFFS not in self.arguments:
                self.set_coeffs([1 for _ in self.arguments[TypeCtrArg.LIST].content])
            self.arguments[TypeCtrArg.LIST].content.append(term.cnt)
            self.arguments[TypeCtrArg.COEFFS].content.append(-1)
        else:
            self.arguments[TypeCtrArg.LIST].content.append(term)
            if TypeCtrArg.COEFFS in self.arguments:
                self.arguments[TypeCtrArg.COEFFS].content.append(1)
        return self

    def to_terms(self):
        vs = self.arguments[TypeCtrArg.LIST].content
        cs = self.arguments[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in self.arguments else None
        return vs if cs is None else [vs[i] * cs[i] for i in range(len(vs))]


class ConstraintCount(ConstraintWithCondition):
    def __init__(self, lst, values, condition, bounds=None):
        super().__init__(TypeCtr.COUNT)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=False)
        self.arg(TypeCtrArg.VALUES, values)
        self.arg(TypeCtrArg.CONDITION, condition)
        self.bounds = (0, len(lst)) if bounds is None else bounds  # the smallest and greatest possible values of the count

    def known_result(self):
        # 1 (resp. 0) if the condition holds for all (resp. none of) the possible values of the count, and None otherwise (or with a variable)
        condition = self.arguments[TypeCtrArg.CONDITION].content
        if not isinstance(condition, (ConditionValue, ConditionInterval, ConditionSet)) or not isinstance(condition.right_operand(), (int, str)):
            return None
        lo, hi = self.bounds
        n = sum(1 for _ in condition.filtering(range(lo, hi + 1)))
        return 1 if n == hi - lo + 1 else 0 if n == 0 else None

    def min_possible_value(self):
        return 0

    def max_possible_value(self):
        return len(self.arguments[TypeCtrArg.LIST].content)


class ConstraintNValues(ConstraintWithCondition):
    def __init__(self, lst, excepting, condition):
        super().__init__(TypeCtr.N_VALUES)
        self.arg(TypeCtrArg.LIST, lst)
        self.arg(TypeCtrArg.EXCEPT, excepting)
        self.arg(TypeCtrArg.CONDITION, condition)
        # the smallest and greatest possible numbers of distinct values (with excepting, all the terms may take excepted values)
        self.bounds = (1 if excepting is None else 0, len(lst))

    known_result = ConstraintCount.known_result

    def min_possible_value(self):
        return self.bounds[0]

    def max_possible_value(self):
        return self.bounds[1]


class ConstraintCardinality(Constraint):
    def __init__(self, lst, values, occurs, closed=False, decomposition=None):
        super().__init__(TypeCtr.CARDINALITY)
        self.arg(TypeCtrArg.LIST, lst)
        assert len(values) == len(occurs)
        self._decomposition_args = (lst, values, occurs, closed) if decomposition is None else decomposition
        #  values = integers_to_string(values)  TODO (and compact form for occurs)
        self.arg(TypeCtrArg.VALUES, values, content_ordered=True, attributes=[(TypeXML.CLOSED, "true")] if closed else [])
        occurs = [str(occ.start) + ".." + str(occ.stop - 1) if isinstance(occ, range) else occ for occ in occurs]  # a range is an interval
        self.arg(TypeCtrArg.OCCURS, occurs, content_ordered=True)

    def to_list(self):
        # a count for each value (and for all the values, with closed), as when the constraint is in a logical expression
        lst, values, occurs, closed = self._decomposition_args
        t = [functions.Count(lst, value=v, condition=(TypeConditionOperator.IN if isinstance(occ, range) else TypeConditionOperator.EQ, occ))
             for v, occ in zip(values, occurs)]
        if closed:
            if any(isinstance(v, Variable) for v in values) and not all(isinstance(v, Variable) for v in values):
                values = [v if isinstance(v, Variable) else auxiliary().replace_int(v) for v in values]
            t.append(functions.Count(lst, values=values, condition=(TypeConditionOperator.EQ, len(lst))))
        return t

    def to_intension(self):
        return functions.conjunction(self.to_list())


''' Connection Constraints '''


class ConstraintMaximum(ConstraintWithCondition):
    def __init__(self, lst, condition=None):
        super().__init__(TypeCtr.MAXIMUM)
        self.arg(TypeCtrArg.LIST, auxiliary().replace_ints(lst))
        self.arg(TypeCtrArg.CONDITION, condition)

    def min_possible_value(self):
        return max(x.dom.smallest_value() if isinstance(x, Variable) else x.possible_values()[0] for x in self.arguments[TypeCtrArg.LIST].content)

    def max_possible_value(self):
        return max(x.dom.greatest_value() if isinstance(x, Variable) else x.possible_values()[-1] for x in self.arguments[TypeCtrArg.LIST].content)

    def all_possible_values(self):  # be careful: may be costly
        max_min = self.min_possible_value()
        s = set()
        for x in self.arguments[TypeCtrArg.LIST].content:
            s.update(v for v in (x.dom.all_values() if isinstance(x, Variable) else x.possible_values()) if v >= max_min)
        return s


class ConstraintMinimum(ConstraintWithCondition):
    def __init__(self, lst, condition=None):
        super().__init__(TypeCtr.MINIMUM)
        self.arg(TypeCtrArg.LIST, auxiliary().replace_ints(lst))
        self.arg(TypeCtrArg.CONDITION, condition)

    def min_possible_value(self):
        return min(x.dom.smallest_value() if isinstance(x, Variable) else x.possible_values()[0] for x in self.arguments[TypeCtrArg.LIST].content)

    def max_possible_value(self):
        return min(x.dom.greatest_value() if isinstance(x, Variable) else x.possible_values()[-1] for x in self.arguments[TypeCtrArg.LIST].content)

    def all_possible_values(self):  # be careful: may be costly
        min_max = self.max_possible_value()
        s = set()
        for x in self.arguments[TypeCtrArg.LIST].content:
            s.update(v for v in (x.dom.all_values() if isinstance(x, Variable) else x.possible_values()) if v <= min_max)
        return s


class ConstraintMaximumArg(ConstraintWithCondition):
    def __init__(self, lst, type_rank=None, condition=None):
        super().__init__(TypeCtr.MAXIMUM_ARG)
        self.attributes = [(TypeCtrArg.RANK, type_rank)] if type_rank and type_rank != TypeRank.ANY else []
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.CONDITION, condition)

    def min_possible_value(self):
        return 0

    def max_possible_value(self):
        return len(self.arguments[TypeCtrArg.LIST].content) - 1


class ConstraintMinimumArg(ConstraintWithCondition):
    def __init__(self, lst, type_rank=None, condition=None):
        super().__init__(TypeCtr.MINIMUM_ARG)
        self.attributes = [(TypeCtrArg.RANK, type_rank)] if type_rank and type_rank != TypeRank.ANY else []
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.CONDITION, condition)

    def min_possible_value(self):
        return 0

    def max_possible_value(self):
        return len(self.arguments[TypeCtrArg.LIST].content) - 1


class ConstraintElement(ConstraintWithCondition):  # currently, not exactly with a general condition
    def __init__(self, lst, *, index, type_rank=None, value=None, condition=None, reified_by=None):
        super().__init__(TypeCtr.ELEMENT)
        if len(lst) == 0:
            error("A constraint Element on an empty list of variables is encountered. Did you write something like x[:j] instead of x[:,j]?")
        error_if(index is not None and index.dom.type != TypeVar.INTEGER, "The index of a list must be an integer variable, which is not the case of " + str(index))
        if index is not None and any(v is None for v in lst):  # the index of a variable in the list would not be its index in the array (#283)
            error("The list " + str(lst) + " has holes (None), and so, cannot be indexed by a variable (constraint Element)")
        self.arg(TypeCtrArg.LIST, lst, content_ordered=index is not None)
        if index is not None:
            lst_flatten = flatten(lst)
            # if index.dom.smallest_value() < 0 or index.dom.greatest_value() >= len(lst_flatten):  # if value outside possible indexes
            #     if not options.force_element_index:
            #         error("Problem with an index ; maybe -force_element_index is appropriate!")
            #     # else:
            #     #     functions.satisfy(index != v for v in index.dom if v < 0 or v >= len(lst_flatten))
            aux = auxiliary().replace_element_index(len(lst_flatten), index)
            index = index if aux is None else aux  # aux is the case when we need another variable to have a correct indexing
            self.arg(TypeCtrArg.INDEX, index, attributes=[(TypeCtrArg.RANK, type_rank)] if type_rank else [])
        if condition:
            self.arg(TypeCtrArg.CONDITION, condition)  # Condition.build_condition((TypeConditionOperator.EQ, value)))
        if reified_by is not None:
            assert index is None and type_rank is None and value is not None and condition is None
            assert isinstance(reified_by, Variable) and reified_by.dom.is_binary()
            self.attributes.append((TypeXML.REIFIED_BY, str(reified_by)))
            self.arg(TypeCtrArg.VALUE, value)
        # self.arg(TypeCtrArg.VALUE, value)

    def min_possible_value(self):
        if isinstance(self.arguments[TypeCtrArg.LIST].content[0], int):
            return min(v for v in self.arguments[TypeCtrArg.LIST].content)
        return min(x.dom.smallest_value() for x in self.arguments[TypeCtrArg.LIST].content)

    def max_possible_value(self):
        if isinstance(self.arguments[TypeCtrArg.LIST].content[0], int):
            return max(v for v in self.arguments[TypeCtrArg.LIST].content)
        return max(x.dom.greatest_value() for x in self.arguments[TypeCtrArg.LIST].content)

    def satisfying_indexes(self):
        # for a list of integers and a condition whose operand is not a variable (which XCSP3-core does not allow, #294), the indexes (in the domain
        # of the index) of the integers satisfying the condition, and None otherwise
        if TypeCtrArg.INDEX not in self.arguments or TypeCtrArg.CONDITION not in self.arguments:  # as for an element reified (#305)
            return None
        lst = self.arguments[TypeCtrArg.LIST].content
        condition = self.arguments[TypeCtrArg.CONDITION].content
        if not isinstance(lst[0], int) or not isinstance(condition, (ConditionValue, ConditionInterval, ConditionSet)):
            return None
        values = set(condition.filtering(set(lst)))
        return [k for k in self.arguments[TypeCtrArg.INDEX].content.dom.all_values() if lst[k] in values]

    def on_01_terms(self):
        # True iff the list contains only 0/1 variables and integers 0 and 1, so that the element is a Boolean (#291)
        return all(t in (0, 1) if isinstance(t, int) else isinstance(t, Variable) and t.dom.is_binary() for t in flatten(self.arguments[TypeCtrArg.LIST].content))


class ConstraintElementMatrix(ConstraintWithCondition):
    def __init__(self, lst, index1, index2, value=None, start_row_index=0, start_col_index=0):
        super().__init__(TypeCtr.ELEMENT)
        for index in (index1, index2):
            error_if(index.dom.type != TypeVar.INTEGER, "The index of a matrix must be an integer variable, which is not the case of " + str(index))
        if any(v is None for row in lst for v in row):  # the indexes of a variable in the matrix would not be its indexes in the array (#283)
            error("The matrix " + str(lst) + " has holes (None), and so, cannot be indexed by variables (constraint Element)")
        self.matrix = lst
        self.arg(TypeCtrArg.MATRIX, matrix_to_string(lst), content_compressible=lst, variables=lst,  # side-effect use of content_compressible for matrix
                 attributes=([(TypeCtrArg.ST.START_ROW_INDEX, start_row_index)] if start_row_index else []) + (
                     [(TypeCtrArg.START_COL_INDEX, start_col_index)] if start_col_index else []))

        aux1 = auxiliary().replace_element_index(len(lst), index1)
        index1 = index1 if aux1 is None else aux1  # aux1 is the case when we need another variable to have a correct indexing
        aux2 = auxiliary().replace_element_index(len(lst[0]), index2)
        index2 = index2 if aux2 is None else aux2  # aux2 is the case when we need another variable to have a correct indexing

        self.arg(TypeCtrArg.INDEX, [index1, index2], content_ordered=True)
        if value:
            self.arg(TypeCtrArg.CONDITION, Condition.build_condition((TypeConditionOperator.EQ, value)))
        # self.arg(TypeCtrArg.VALUE, value)

    def min_possible_value(self):
        if isinstance(self.matrix[0][0], int):
            return min(v for row in self.matrix for v in row)
        return min(x.dom.smallest_value() for row in self.matrix for x in row)

    def max_possible_value(self):
        if isinstance(self.matrix[0][0], int):
            return max(v for row in self.matrix for v in row)
        return max(x.dom.greatest_value() for row in self.matrix for x in row)


class ConstraintChannel(ConstraintUnmergeable):
    def __init__(self, list1, start_index1, list2, start_index2):
        super().__init__(TypeCtr.CHANNEL)
        assert list1 is not None and len(list1) > 1  # the degenerated cases are handled in Channel() (#315)

        def att(v):  # the start index is written in the XCSP3 file: the solvers have to handle it, or to say that it is not implemented (#313)
            assert isinstance(v, int), "the start index " + str(v) + " must be an integer (checked in Channel())"
            return [(TypeCtrArg.START_INDEX, v)] if v != 0 else []

        if list2 is None:  # first variant of channel
            assert start_index2 == 0
            self.arg(TypeCtrArg.LIST, list1, content_ordered=True, attributes=att(start_index1))
        elif len(list2) > 1:  # second variant of channel
            assert len(list1) <= len(list2)
            # lifted: one list of attributes per list (not concatenated: with a single start index, it would not say which list it belongs to)
            self.arg(TypeCtrArg.LIST, [list1, list2], content_ordered=True, lifted=True,
                     attributes=None if start_index1 == start_index2 == 0 else [att(start_index1), att(start_index2)])
        else:  # third variant of channel
            assert all(set(var.dom.all_values()) <= {0, 1} for var in list1) and start_index2 == 0
            self.arg(TypeCtrArg.LIST, list1, content_ordered=True, attributes=att(start_index1))
            self.arg(TypeCtrArg.VALUE, list2)


''' Packing and Scheduling Constraints '''


class ConstraintNoOverlap(ConstraintUnmergeable):
    def __init__(self, origins, lengths, zero_ignored):
        super().__init__(TypeCtr.NO_OVERLAP)
        self.arg(TypeCtrArg.ORIGINS, "".join(["(" + ",".join(str(v) for v in t) + ")" for t in origins]) if isinstance(origins[0], tuple) else origins,
                 content_ordered=True, variables=origins)
        self.arg(TypeCtrArg.LENGTHS, "".join(["(" + ",".join(str(v) for v in t) + ")" for t in lengths]) if isinstance(lengths[0], tuple) else lengths,
                 content_ordered=True, variables=lengths)
        if not zero_ignored:
            self.attributes.append((TypeXML.ZERO_IGNORED, str(zero_ignored).lower()))


class ConstraintCumulative(Constraint):  # TODO inheriting from ConstraintWithCondition instead? is this a pb?
    def __init__(self, origins, lengths, ends, heights, condition):
        super().__init__(TypeCtr.CUMULATIVE)
        self.arg(TypeCtrArg.ORIGINS, origins, content_ordered=True)
        self.arg(TypeCtrArg.LENGTHS, lengths, content_ordered=True)
        self.arg(TypeCtrArg.ENDS, ends, content_ordered=True)
        self.arg(TypeCtrArg.HEIGHTS, heights, content_ordered=True)
        self.arg(TypeCtrArg.CONDITION, condition)


class ConstraintBinPacking(ConstraintUnmergeable):
    def __init__(self, lst, sizes, *, limits=None, loads=None, condition=None):
        super().__init__(TypeCtr.BIN_PACKING)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.SIZES, sizes, content_ordered=True)
        if limits is not None:
            assert isinstance(limits, list) and loads is None and condition is None
            self.arg(TypeCtrArg.LIMITS, limits, content_ordered=True)
        elif loads is not None:
            assert isinstance(loads, list) and limits is None and condition is None
            self.arg(TypeCtrArg.LOADS, loads, content_ordered=True)
        else:
            self.arg(TypeCtrArg.CONDITION, condition)


class ConstraintKnapsack(ConstraintWithCondition):
    def __init__(self, lst, weights, wcondition, profits, pcondition):
        super().__init__(TypeCtr.KNAPSACK)
        self.vars = lst
        self.profits = profits
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.WEIGHTS, weights, content_ordered=True)
        self.arg(TypeCtrArg.LIMIT, wcondition)  # temporarily, we use LIMIT (but will be replaced by CONDITION later)
        self.arg(TypeCtrArg.PROFITS, profits, content_ordered=True)
        self.arg(TypeCtrArg.CONDITION, pcondition)

    def min_possible_value(self):
        return sum(self.vars[i].dom.smallest_value() * self.profits[i] for i in range(len(self.vars)))

    def max_possible_value(self):
        return sum(self.vars[i].dom.greatest_value() * self.profits[i] for i in range(len(self.vars)))

    def close_to(self, other):
        return False


class ConstraintFlow(Constraint):  # TODO inheriting from ConstraintWithCondition instead?
    def __init__(self, lst, balance, arcs, weights, condition):
        super().__init__(TypeCtr.FLOW)
        self.arg(TypeCtrArg.LIST, lst, content_ordered=True)
        self.arg(TypeCtrArg.BALANCE, balance, content_ordered=True)
        self.arg(TypeCtrArg.ARCS, matrix_to_string(arcs), content_ordered=True)
        if weights is not None:
            self.arg(TypeCtrArg.WEIGHTS, weights, content_ordered=True)
            self.arg(TypeCtrArg.CONDITION, condition)


''' Constraints on Graphs'''


class ConstraintCircuit(Constraint):
    def __init__(self, variables, start_index, size):
        super().__init__(TypeCtr.CIRCUIT)
        if start_index != 0:
            self.attributes.append((TypeCtrArg.START_INDEX, start_index))
        self.arg(TypeCtrArg.LIST, variables, content_ordered=True)
        self.arg(TypeCtrArg.SIZE, size)


''' Other Constraints '''


class ConstraintClause(Constraint):
    def __init__(self, variables, phases):
        super().__init__(TypeCtr.CLAUSE)
        self.arg(TypeCtrArg.LIST, [str(v) if phases[i] else "not(" + str(v) + ")" for i, v in enumerate(variables)], content_ordered=True,
                 variables=variables)


class ConstraintAdhoc(ConstraintUnmergeable):
    def __init__(self, form, note, d):
        super().__init__(TypeCtr.ADHOC)
        assert isinstance(form, str) and (note is None or isinstance(note, str))
        self.arg(TypeCtrArg.FORM, form)
        if note:
            self.arg(TypeCtrArg.NOTE, note)
        for k, v in d.items():
            self.arg(k, v, content_ordered=True, adhoc=True)


class ConstraintInstantiationRefutation(Constraint):
    def __init__(self, variables, values, name):
        super().__init__(name)
        if isinstance(values, int):
            values = [values] * len(variables)
        assert len(variables) == len(values)
        self.arg(TypeCtrArg.LIST, variables, content_ordered=True)
        self.arg(TypeCtrArg.VALUES, values, content_ordered=True)

    def to_list(self):
        lst = self.arguments[TypeCtrArg.LIST].content_original
        values = self.arguments[TypeCtrArg.VALUES].content_original
        assert len(lst) == len(values)
        if self.name == TypeCtr.INSTANTIATION:
            return [lst[i] == values[i] for i in range(len(lst))]
        else:
            return [lst[i] != values[i] for i in range(len(lst))]

    def to_intension(self):
        return functions.conjunction(self.to_list())


class ConstraintInstantiation(ConstraintInstantiationRefutation):
    def __init__(self, variables, values):
        super().__init__(variables, values, TypeCtr.INSTANTIATION)


class ConstraintRefutation(ConstraintInstantiationRefutation):
    def __init__(self, variables, values):
        super().__init__(variables, values, TypeCtr.REFUTATION)


''' Slide Constraints (when posted directly) '''


class ConstraintSlide(ConstraintUnmergeable):
    def __init__(self, variables, slide_expression, circular=None, offset=None, collect=None):
        super().__init__(TypeCtr.SLIDE)
        assert slide_expression is not None  # the meta-constraint is defined directly by the user
        variables = list(variables) if isinstance(variables, tuple) else variables
        if circular is True:
            self.attributes.append((TypeXML.CIRCULAR, "true"))
        n_offsets = 0 if offset is None else 1 if isinstance(offset, int) else len(offset)
        n_collects = 0 if collect is None else 1 if isinstance(collect, int) else len(collect)
        assert n_offsets == 0 or n_collects == 0 or n_offsets == n_collects
        k = max(1, n_offsets, n_collects)
        if k == 1:  # only one list
            atts = ([(TypeXML.OFFSET, offset)] if offset is not None and offset != 1 else []) + \
                   ([(TypeXML.COLLECT, collect)] if collect is not None and collect != 1 else [])
            self.arg(TypeCtrArg.LIST, flatten(variables), content_ordered=True, attributes=atts)
        else:
            assert isinstance(variables, list) and len(variables) == k and all(isinstance(t, (list, tuple)) for t in variables)
            atts = [
                ([(TypeXML.OFFSET, offset[i])] if offset and offset[i] != 1 else [])
                + ([(TypeXML.COLLECT, collect[i])] if collect and collect[i] != 1 else [])
                for i in range(k)]
            self.arg(TypeCtrArg.LIST, variables, lifted=True, content_ordered=True, attributes=atts)
        self.arg(TypeCtrArg.INTENTION, slide_expression)  # possibly transformed into extension later in xcsp


class ConstraintDummyConstant(ConstraintUnmergeable):
    def __init__(self, val):
        super().__init__(TypeCtr.DUMMY)
        assert isinstance(val, int)
        self.val = val

    def __eq__(self, other):
        if isinstance(other, (Node, Variable)):
            return other == self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val == other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val == other else 0)

    def __ne__(self, other):
        if isinstance(other, (Node, Variable)):
            return other != self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val != other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val != other else 0)

    def __lt__(self, other):
        if isinstance(other, (Node, Variable)):
            return other > self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val < other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val < other else 0)

    def __le__(self, other):
        if isinstance(other, (Node, Variable)):
            return other >= self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val <= other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val <= other else 0)

    def __ge__(self, other):
        if isinstance(other, (Node, Variable)):
            return other <= self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val >= other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val >= other else 0)

    def __gt__(self, other):
        if isinstance(other, (Node, Variable)):
            return other < self.val  # for building a new tree expression
        if isinstance(other, ConstraintDummyConstant):
            return ConstraintDummyConstant(1 if self.val > other.val else 0)
        assert isinstance(other, int)
        return ConstraintDummyConstant(1 if self.val > other else 0)

    @staticmethod
    def _waiting_in(other):
        # True (or False) given by Python for an expression 'in' (or 'not in'), whose constraint waits in the queue queue_in (see tools/curser.py)
        return type(other) is bool and len(curser.queue_in) > 0

    def __or__(self, other):
        assert self.val in (0, 1), "The operator | can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(self.val)
        if ConstraintDummyConstant._waiting_in(other):  # the expression e (x in S, for example) is the last one put in the queue
            if self.val == 1:
                curser.queue_in.pop()  # true | e is true: the expression e is discarded
                return self
            return other  # false | e is e, which remains in the queue
        if isinstance(other, ConstraintDummyConstant):
            assert other.val in (0, 1), "The operator | can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(other.val)
            return ConstraintDummyConstant(self.val | other.val)
        assert isinstance(other, (ECtr, Node, Variable)), ("A constraint known when compiling (for example, Exist([]) on no term, or Exist(x, value=v) when "
            "no variable of x can take the value v) can be combined with the operator | only with a constraint, an expression or a variable, which is not the case of " + str(other))
        return self if self.val == 1 else other  # true | e is true, and false | e is e

    __ror__ = __or__  # e | c (e being, for example, an expression 'in', which gives a Boolean)

    def __and__(self, other):
        assert self.val in (0, 1), "The operator & can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(self.val)
        if ConstraintDummyConstant._waiting_in(other):  # the expression e (x in S, for example) is the last one put in the queue
            if self.val == 0:
                curser.queue_in.pop()  # false & e is false: the expression e is discarded
                return self
            return other  # true & e is e, which remains in the queue
        if isinstance(other, ConstraintDummyConstant):
            assert other.val in (0, 1), "The operator & can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(other.val)
            return ConstraintDummyConstant(self.val & other.val)
        assert isinstance(other, (ECtr, Node, Variable)), ("A constraint known when compiling (for example, Exist([]) on no term, or Exist(x, value=v) when "
            "no variable of x can take the value v) can be combined with the operator & only with a constraint, an expression or a variable, which is not the case of " + str(other))
        return other if self.val == 1 else self  # true & e is e, and false & e is false

    __rand__ = __and__  # e & c

    def __xor__(self, other):
        assert self.val in (0, 1), "The operator ^ can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(self.val)
        if ConstraintDummyConstant._waiting_in(other):  # the expression e (x in S, for example) is the last one put in the queue
            return other if self.val == 0 else not other  # false ^ e is e, and true ^ e is ~e (x in S becoming x not in S), which remains in the queue
        if isinstance(other, ConstraintDummyConstant):
            assert other.val in (0, 1), "The operator ^ can only be applied to a Boolean constant (0 for false, 1 for true), which is not the case of " + str(other.val)
            return ConstraintDummyConstant(self.val ^ other.val)
        assert isinstance(other, (ECtr, Node, Variable)), ("A constraint known when compiling (for example, Exist([]) on no term, or Exist(x, value=v) when "
            "no variable of x can take the value v) can be combined with the operator ^ only with a constraint, an expression or a variable, which is not the case of " + str(other))
        return other if self.val == 0 else ~other  # false ^ e is e, and true ^ e is ~e

    __rxor__ = __xor__  # e ^ c

    def __add__(self, other):
        if isinstance(other, int):
            return ConstraintDummyConstant(self.val + other)
        return other if self.val == 0 else other + self.val

    __radd__ = __add__

    def __sub__(self, other):  # self - other
        if isinstance(other, int):
            return ConstraintDummyConstant(self.val - other)
        return -other if self.val == 0 else self.val - other

    def __rsub__(self, other):  # other - self
        if isinstance(other, int):
            return ConstraintDummyConstant(other - self.val)
        return other if self.val == 0 else other - self.val

    def __mul__(self, other):
        if isinstance(other, int):
            return ConstraintDummyConstant(self.val * other)
        return self if self.val == 0 else other if self.val == 1 else other * self.val

    __rmul__ = __mul__

    def __floordiv__(self, other):  # self // other
        if isinstance(other, int):
            return ConstraintDummyConstant(self.val // other)
        return self if self.val == 0 else self.val // other

    def __rfloordiv__(self, other):  # other // self
        if isinstance(other, int):
            return ConstraintDummyConstant(other // self.val)
        return other if self.val == 1 else other // self.val

    def __mod__(self, other):  # self % other
        if isinstance(other, int):
            return ConstraintDummyConstant(self.val % other)
        return self if self.val == 0 else self.val % other

    def __rmod__(self, other):  # other % self
        if isinstance(other, int):
            return ConstraintDummyConstant(other % self.val)
        return 0 if self.val == 1 else other % self.val

    def __invert__(self):
        assert self.val in (0, 1)
        return ConstraintDummyConstant(1 if self.val == 0 else 0)

    def __neg__(self):
        return ConstraintDummyConstant(-self.val)

    def __pos__(self):
        return self

    def __abs__(self):
        return ConstraintDummyConstant(abs(self.val))

    def __index__(self):  # for using the constant as an index, as in x[c], or in range(c)
        return self.val

    def __str__(self):
        return "Dummy: " + str(self.val)

    def canonization(self, strong=True):
        return self


''' PartialConstraints and ScalarProduct '''


class Decomposition(list):
    # the constraints decomposing a constraint (as a Cumulative whose condition is not lt or le, #354), posted as a list of constraints;
    # in a logical expression, the decomposition is the conjunction of these constraints

    def to_node(self):
        return functions.conjunction(self) if len(self) > 0 else ConstraintDummyConstant(1)

    def __invert__(self):
        return ~self.to_node()

    def __or__(self, other):
        return self.to_node() | other

    def __ror__(self, other):
        return other | self.to_node()

    def __and__(self, other):
        return self.to_node() & other

    def __rand__(self, other):
        return other & self.to_node()

    def __xor__(self, other):
        return self.to_node() ^ other

    def __rxor__(self, other):
        return other ^ self.to_node()


class PartialConstraint:  # constraint whose condition has not been given such as 'Sum', 'Count', 'Element', 'maximum', etc.
    def __init__(self, constraint):
        self.constraint = constraint

    @staticmethod
    def complete(c):
        # the constraint c, now with its condition; a count (or a number of distinct values) whose result is known when compiling is a constant
        if isinstance(c, (ConstraintCount, ConstraintNValues)):
            k = c.known_result()
            if k is not None:
                return ConstraintDummyConstant(k)
        if isinstance(c, ConstraintCumulative) and c.arguments[TypeCtrArg.CONDITION].content.operator not in (TypeConditionOperator.LT, TypeConditionOperator.LE):
            return functions._cumulative_decomposition(c)  # the solvers only accept lt and le (#354)
        return ECtr(c)

    def add_condition(self, operator, right_operand):
        if isinstance(right_operand, (int, Variable)):  # or not isinstance(self.constraint, ConstraintSum):  # and isinstance(right_operand, Variable):
            return PartialConstraint.complete(self.constraint.copy().set_condition(operator, right_operand))
        # TODO : which kind of right operand is authorized? just a partial sum?
        assert isinstance(self.constraint, ConstraintSum)
        pc = PartialConstraint.combine_partial_objects(self, TypeNode.SUB, right_operand)  # the 'complex' right operand is moved to the left
        return ECtr(pc.constraint.copy().set_condition(operator, 0))

    def _simplify_with_auxiliary_variables(self, other):
        if isinstance(other, ConstraintDummyConstant):
            other = other.val
        if isinstance(other, (int, Variable)):
            return other
        if isinstance(other, Node):
            return auxiliary().replace_node(other)
        assert isinstance(other, (ScalarProduct, PartialConstraint)), "Wrong type for " + str(other)
        if isinstance(self.constraint, ConstraintSum) and (isinstance(other, ScalarProduct) or isinstance(other.constraint, ConstraintSum)):
            return other
        assert isinstance(self.constraint, ConstraintWithCondition) and isinstance(other.constraint, ConstraintWithCondition), "Wrong type for " + str(
            other.constraint) + " or/and " + str(self.constraint)
        return auxiliary().replace_partial_constraint(other)

    def _simplify_operation(self, other):
        assert isinstance(self.constraint, ConstraintWithCondition)
        if isinstance(other, int):
            return auxiliary().replace_partial_constraint(self), other
        if isinstance(self.constraint, ConstraintSum) and (not isinstance(other, PartialConstraint) or isinstance(other.constraint, ConstraintSum)):
            return None  # we can combine partial sums and terms
        if not isinstance(self.constraint, ConstraintSum) and not isinstance(other, PartialConstraint):
            return auxiliary().replace_partial_constraint(self), other
        assert isinstance(other.constraint, ConstraintWithCondition)
        return auxiliary().replace_partial_constraint(self), auxiliary().replace_partial_constraint(other)

    def __eq__(self, other):
        if isinstance(self.constraint, ConstraintElement):
            tab = self.constraint.arguments[TypeCtrArg.LIST].content
            idx = self.constraint.arguments[TypeCtrArg.INDEX].content
            if isinstance(other, tuple) and len(other) > 0:  # a tuple is compared as a list (#293)
                other = list(other)
            if is_1d_list(other, (int, Variable)):
                if not isinstance(tab, list) or any(not isinstance(row, (tuple, list)) or len(row) != len(other) for row in tab):  # #292
                    error("The element " + str(self) + " cannot be compared with the list " + str(other) + ": only an element on a list of rows (of "
                          + str(len(other)) + " integers) can be compared with a list")
                if isinstance(tab[0], tuple):
                    tab = curser.cp_array([curser.cp_array(row) for row in tab])
                return [tab[:, i][idx] == other[i] for i in range(len(other))]
            elif isinstance(other, (set, frozenset)):
                # for the moment, one possible use is handled below TODO other possible uses
                assert all(isinstance(v, Variable) for v in other)
                other = sorted(list(other), key=lambda x: x.id)  # we need to impose an order to build a table constraint
                assert isinstance(idx, Variable) and all(isinstance(t, (tuple, list, set, frozenset)) and all(isinstance(v, int) for v in t) for t in tab)
                tab = [sorted(list(set(t))) for t in tab]  # to discard possible multi-occurrences (raise a waring if it is not the case?)
                T = []
                for i, row in enumerate(tab):
                    assert len(row) <= len(other)
                    for p in permutations(row):
                        for c in combinations(range(len(other)), len(row)):
                            T.append((i,) + tuple(inside(row) if j not in c else p[c.index(j)] for j in range(len(other))))
                return (idx, other) in T
        other = self._simplify_with_auxiliary_variables(other)
        if isinstance(self.constraint, (ConstraintElement, ConstraintElementMatrix)) and isinstance(other, (int, Variable)):
            if isinstance(self.constraint, ConstraintElement):
                arg = self.constraint.arguments[TypeCtrArg.LIST]
                arg.content = flatten(arg.content)  # we need to flatten now because it has not been done before
            # return ECtr(self.constraint.set_value(other))  # only value must be replaced for these constraints
            return ECtr(self.constraint.copy().set_condition(TypeConditionOperator.EQ, other))  # the condition must be replaced
        return self.add_condition(TypeConditionOperator.EQ, other)
        # pair = self._simplify_with_auxiliary_variables(other)
        # return Node.build(TypeNode.EQ, pair) if pair else self.add_condition(TypeConditionOperator.EQ, other)

    def __neg__(self):
        if isinstance(self.constraint, ConstraintSum):
            args = self.constraint.arguments
            cs = args[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in args else [1] * len(args[TypeCtrArg.LIST].content)
            return PartialConstraint(self.constraint.copy().set_coeffs([-c for c in cs]))
        return - auxiliary().replace_partial_constraint(self)

    def __ne__(self, other):
        return self.add_condition(TypeConditionOperator.NE, self._simplify_with_auxiliary_variables(other))

    def __lt__(self, other):
        return self.add_condition(TypeConditionOperator.LT, self._simplify_with_auxiliary_variables(other))

    def __le__(self, other):
        return self.add_condition(TypeConditionOperator.LE, self._simplify_with_auxiliary_variables(other))

    def __ge__(self, other):
        return self.add_condition(TypeConditionOperator.GE, self._simplify_with_auxiliary_variables(other))

    def __gt__(self, other):
        return self.add_condition(TypeConditionOperator.GT, self._simplify_with_auxiliary_variables(other))

    def __add__(self, other):
        if isinstance(self.constraint, ConstraintSum):
            if isinstance(other, (int, ECtr)) or isinstance(other, PartialConstraint) and not isinstance(other.constraint, ConstraintSum):
                return PartialConstraint(self.constraint.copy().add(other))
        if isinstance(other, PartialConstraint) and isinstance(other.constraint, ConstraintSum):
            if not isinstance(self.constraint, ConstraintSum):
                return PartialConstraint(other.constraint.copy().add(self))
        pair = self._simplify_operation(other)
        return Node.build(TypeNode.ADD, pair) if pair else PartialConstraint.combine_partial_objects(self, TypeNode.ADD, other)

    __radd__ = __add__

    def __sub__(self, other):
        if isinstance(self.constraint, ConstraintSum):
            if isinstance(other, (int, ECtr)) or isinstance(other, PartialConstraint) and not isinstance(other.constraint, ConstraintSum):
                return PartialConstraint(self.constraint.copy().add(-other))
        if isinstance(other, PartialConstraint) and isinstance(other.constraint, ConstraintSum):
            if not isinstance(self.constraint, ConstraintSum):  # self - other is -other + self
                return -other + self
        pair = self._simplify_operation(other)
        return Node.build(TypeNode.SUB, pair) if pair else PartialConstraint.combine_partial_objects(self, TypeNode.SUB, other)

    def __rsub__(self, other):  # other - self
        return Node.build(TypeNode.SUB, other, self)  # TODO better way of handling this? (and if other is not an int?)

    def __mul__(self, other):
        if not isinstance(other, int):
            pair = self._simplify_operation(other)
            if pair is None and isinstance(other, (Variable, Node, PartialConstraint)):  # a sum multiplied by a variable, an expression or a sum
                pair = (auxiliary().replace_partial_constraint(self), auxiliary().replace_partial_constraint(other) if isinstance(other, PartialConstraint) else other)
            return Node.build(TypeNode.MUL, pair) if pair else PartialConstraint.combine_partial_objects(self, TypeNode.MUL, other)
        if not isinstance(self.constraint, ConstraintSum):
            return Node.build(TypeNode.MUL, self._simplify_operation(other))
        # we have a ConstraintSum (self) and an integer (other)
        args = self.constraint.arguments
        # if not options.keep_sum and TypeCtrArg.COEFFS not in args:  # or only 1 as coeffs? TODO
        #     return auxiliary().replace_partial_constraint(self) * other
        cs = args[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in args else [1] * len(args[TypeCtrArg.LIST].content)
        return PartialConstraint(self.constraint.copy().set_coeffs([c * other for c in cs]))

    __rmul__ = __mul__

    def __floordiv__(self, other):  # self // other
        return Node.build(TypeNode.DIV, self, other)

    def __rfloordiv__(self, other):  # other // self
        return Node.build(TypeNode.DIV, other, auxiliary().replace_partial_constraint(self))  # auxiliary() solicited  for possibly removing 0 of the domain

    def __mod__(self, other):  # self % other
        return Node.build(TypeNode.MOD, self, other)

    def __rmod__(self, other):  # other // self
        return Node.build(TypeNode.MOD, other, auxiliary().replace_partial_constraint(self))  # auxiliary() solicited  for possibly removing 0 of the domain

    def _boolean(self):
        # a component used as a Boolean in a logical operation (as the element of a list of 0/1 terms) is replaced by an auxiliary variable,
        # which must be 0/1 (#291)
        x = auxiliary().replace_partial_constraint(self)
        if not (0 <= x.dom.smallest_value() and x.dom.greatest_value() <= 1):
            error("The component " + str(self) + " is not a constraint: it must be subject to a condition, as in Sum(x) > 10")
        return x

    def __and__(self, other):
        return self._boolean() & other

    def __rand__(self, other):
        return other & self._boolean()

    def __or__(self, other):
        return self._boolean() | other

    def __ror__(self, other):
        return other | self._boolean()

    def __xor__(self, other):
        return self._boolean() ^ other

    def __rxor__(self, other):
        return other ^ self._boolean()

    def __invert__(self):
        return ~self._boolean()

    def __getitem__(self, i):
        assert isinstance(self.constraint, ConstraintElement), (
                "\nBad form. Did you forget to use parentheses? " + "For example, you must write (x[0] == x[1])  | (x[0] == x[2]) " +
                "instead of (x[0] == x[1])  or (x[0] == x[2])")
        lst = self.constraint.arguments[TypeCtrArg.LIST].content
        assert is_matrix(lst), "Variables in element constraint must be in the form of matrix"
        index = self.constraint.arguments[TypeCtrArg.INDEX].content
        if isinstance(i, ConstraintDummyConstant):
            i = i.val
        if isinstance(i, Node):
            i = auxiliary().replace_element_index(max(len(row) for row in lst), i)
        if isinstance(i, Variable):
            if all(len(row) == 1 for row in lst):  # a matrix of one column, XCSP3-core requiring at least two columns: an element on it (#298)
                pc = PartialConstraint(ConstraintElement([row[0] for row in lst], index=index))
                return auxiliary().with_guards(pc, auxiliary().identical_index_guards(1, i))  # the column index must be 0
            return PartialConstraint(ConstraintElementMatrix(lst, index, i))
        if isinstance(i, int):
            return PartialConstraint(ConstraintElement(lst[:, i], index=index))
        return self

    def __contains__(self, item):
        assert isinstance(self.constraint, ConstraintElement) and isinstance(item, Variable)
        lst = self.constraint.arguments[TypeCtrArg.LIST].content
        index = self.constraint.arguments[TypeCtrArg.INDEX].content
        assert is_2d_list(lst, int) and isinstance(index, Variable)
        return (index, item) in sorted([(i, v) for i, t in enumerate(lst) for v in t])

    def _with_set_condition(self, operator, right_operand):
        c = self.constraint.copy().set_condition(operator, right_operand)
        return PartialConstraint.complete(c) if isinstance(c, ConstraintCumulative) else ECtr(c)  # a Cumulative with in or notin is decomposed (#354)

    def among(self, right_operand):
        return self._with_set_condition(TypeConditionOperator.IN, right_operand)

    def is_in(self, right_operand):
        return self._with_set_condition(TypeConditionOperator.IN, right_operand)

    def not_among(self, right_operand):
        return self._with_set_condition(TypeConditionOperator.NOTIN, right_operand)

    def is_not_in(self, right_operand):
        return self._with_set_condition(TypeConditionOperator.NOTIN, right_operand)

    def __str__(self):
        c = self.constraint
        # assert len(c.arguments) == 2
        s = str(c.name) + "("
        for k, v in c.arguments.items():
            s = s + str(v) + ","
        return s[:-1] + ")"
        # return s + str(compact(c.arguments[TypeCtrArg.LIST].content)) + ")"

    @staticmethod
    def combine_partial_objects(obj1, operator, obj2):  # currently, only partial sums can be combined
        assert operator in {TypeNode.ADD, TypeNode.SUB}
        if isinstance(obj1, ConstraintDummyConstant):
            obj1 = obj1.val
        if isinstance(obj2, ConstraintDummyConstant):
            obj2 = obj2.val
        if isinstance(obj1, ScalarProduct):
            obj1 = PartialConstraint(ConstraintSum(obj1.variables, obj1.coeffs, None))  # to be sure to have at least one PartialConstraint
        # if isinstance(obj2, ScalarProduct):
        #     obj2 = PartialConstraint(ConstraintSum(obj2.variables, obj2.coeffs, None))  # to be sure to have at least one PartialConstraint
        assert isinstance(obj1, PartialConstraint) or isinstance(obj2, PartialConstraint)
        if obj2 is None:
            return obj1
        inverted, obj1, obj2 = (False, obj1, obj2) if isinstance(obj1, PartialConstraint) else (True, obj2, obj1)
        pair = obj2.var_val_if_binary_type(TypeNode.MUL) if isinstance(obj2, Node) else None
        if pair:
            obj2 = PartialConstraint(ConstraintSum([pair[0]], [pair[1]], None))
        elif isinstance(obj2, (Variable, Node)):
            obj2 = PartialConstraint(ConstraintSum([obj2], [1], None))
        elif isinstance(obj2, ScalarProduct):
            obj2 = PartialConstraint(ConstraintSum(obj2.variables, obj2.coeffs, None))
        elif isinstance(obj2, int):
            if obj2 == 0 and not inverted:
                return obj1
            aux = auxiliary().replace_partial_constraint(obj1)
            return aux + obj2 if operator is TypeNode.ADD else aux - obj2 if not inverted else obj2 - aux
        elif not isinstance(obj2, PartialConstraint):
            error("The type of the operand of the partial constraint is wrong as it is " + str(type(obj2)))
        obj1, obj2 = (obj1, obj2) if not inverted else (obj2, obj1)  # we invert back
        assert isinstance(obj1, PartialConstraint) and isinstance(obj2, PartialConstraint)
        c1, c2 = obj1.constraint, obj2.constraint
        if not isinstance(c2, ConstraintSum):
            aux1, aux2 = auxiliary().replace_partial_constraint(obj1), auxiliary().replace_partial_constraint(obj2)
            return aux1 + aux2 if operator is TypeNode.ADD else aux1 - aux2
        assert isinstance(c1, ConstraintSum) and isinstance(c2, ConstraintSum), str(type(c1)) + " " + str(type(c2))
        args1, args2 = c1.arguments, c2.arguments
        vs1, vs2 = args1[TypeCtrArg.LIST].content, args2[TypeCtrArg.LIST].content
        cs1 = args1[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in args1 else [1] * len(vs1)
        cs2 = args2[TypeCtrArg.COEFFS].content if TypeCtrArg.COEFFS in args2 else [1] * len(vs2)
        cs2 = [-c for c in cs2] if operator == TypeNode.SUB else cs2
        return PartialConstraint(ConstraintSum(vs1 + vs2, cs1 + cs2, None))


class ScalarProduct:
    def __init__(self, variables, coefficients):
        variables = list(variables) if isinstance(variables, tuple) else variables
        coefficients = list(coefficients) if isinstance(coefficients, tuple) else coefficients
        assert isinstance(variables, list) and isinstance(coefficients, (int, list, range)), str(variables) + " " + str(coefficients)
        variables = flatten(variables, keep_none=True)
        coefficients = [coefficients] * len(variables) if isinstance(coefficients, int) else flatten(coefficients, keep_none=True)
        if len(variables) != len(coefficients):
            error("A scalar product requires as many coefficients as variables, which is not the case of " + str(coefficients) + " for " + str(variables))
        self.variables, self.coeffs = [], []
        for x, c in zip(variables, coefficients):
            if x is None:  # a hole (e.g., in an array) is discarded with its coefficient
                continue
            if type(c) is bool or not isinstance(c, (int, Variable, Node)):
                error("A coefficient of a scalar product must be an integer, a variable or an expression, which is not the case of " + str(c))
            self.variables.append(x)
            self.coeffs.append(c)
        n0s = len(list(v for v in self.coeffs if isinstance(v, int) and v == 0))  # TODO hard coding (10% below)
        if n0s > 0 and not options.unchange_scalar and ((n0s * 100) // len(self.coeffs) > 10):
            indexes = [i for i in range(len(self.variables)) if not isinstance(self.coeffs[i], int) or self.coeffs[i] != 0]
            self.variables = [self.variables[i] for i in indexes]
            self.coeffs = [self.coeffs[i] for i in indexes]
        if any(isinstance(x, ECtr) for x in self.variables):  # a constraint (as x[i] == 2, i being a variable) is its 0/1 value (#304)
            self.variables = [value_of_constraint(x) if isinstance(x, ECtr) else x for x in self.variables]
        if len(auxiliary().guards) > 0:  # each Boolean term is its own Boolean context, as in MiniZinc (#284)
            self.variables = [auxiliary().own_context(x) for x in self.variables]

    def _combine_with(self, operator, right_operand):
        if len(self.variables) == 1 and isinstance(right_operand, (int, Variable, Node)):  # XCSP3-core requires at least two terms in a sum
            return Node.build(operator, self.variables[0] * self.coeffs[0], right_operand)
        if len(self.variables) == 0:
            pc = ConstraintDummyConstant(0)
        else:
            pc = PartialConstraint(ConstraintSum(self.variables, self.coeffs, None))
        if isinstance(right_operand, ConstraintDummyConstant):
            right_operand = right_operand.val
        if isinstance(right_operand, Node) and right_operand.var_val_if_binary_type(TypeNode.MUL):
            return pc.add_condition(operator, right_operand)
        if operator == TypeConditionOperator.LT:
            return pc < right_operand
        if operator == TypeConditionOperator.LE:
            return pc <= right_operand
        if operator == TypeConditionOperator.GE:
            return pc >= right_operand
        if operator == TypeConditionOperator.GT:
            return pc > right_operand
        if operator == TypeConditionOperator.EQ:
            return pc == right_operand
        if operator == TypeConditionOperator.NE:
            return pc != right_operand
        assert False

    def __lt__(self, other):
        return self._combine_with(TypeConditionOperator.LT, other)

    def __le__(self, other):
        return self._combine_with(TypeConditionOperator.LE, other)

    def __ge__(self, other):
        return self._combine_with(TypeConditionOperator.GE, other)

    def __gt__(self, other):
        return self._combine_with(TypeConditionOperator.GT, other)

    def __eq__(self, other):
        return self._combine_with(TypeConditionOperator.EQ, other)

    def __ne__(self, other):
        return self._combine_with(TypeConditionOperator.NE, other)

    def __add__(self, other):
        return PartialConstraint.combine_partial_objects(self, TypeNode.ADD, other)

    __radd__ = __add__

    def __sub__(self, other):
        return PartialConstraint.combine_partial_objects(self, TypeNode.SUB, other)

    def __rsub__(self, other):  # other - self
        pc = PartialConstraint(ConstraintSum(self.variables, self.coeffs, None))
        return PartialConstraint.combine_partial_objects(other, TypeNode.SUB, pc)

    def __mul__(self, other):
        if isinstance(other, int):
            for i in range(len(self.coeffs)):
                self.coeffs[i] *= other
            return self
        return Node.build(TypeNode.MUL, self, other)

    __rmul__ = __mul__

    def __floordiv__(self, other):
        return Node.build(TypeNode.DIV, self, other)

    def __rfloordiv__(self, other):
        return Node.build(TypeNode.DIV, other, auxiliary().replace_scalar_product(self))  # auxiliary() solicited  for possibly removing 0 of the domain

    def __mod__(self, other):
        return Node.build(TypeNode.MOD, self, other)

    def __rmod__(self, other):
        return Node.build(TypeNode.MOD, other, auxiliary().replace_scalar_product(self))  # auxiliary() solicited  for possibly removing 0 of the domain

    def __neg__(self):
        return ScalarProduct(self.variables, [-c for c in self.coeffs])

    def to_terms(self):
        return [self.variables[i] * self.coeffs[i] for i in range(len(self.variables))]

    def to_partial_sum(self):
        # the partial sum of the scalar product, with its coefficients (possibly variables), or its single term (XCSP3-core requiring at least two terms)
        if len(self.variables) == 1:
            return self.variables[0] * self.coeffs[0]
        return PartialConstraint(ConstraintSum(self.variables, self.coeffs, None))


class _Auxiliary:
    cache_ints = dict()
    cache_nodes = dict()

    def __init__(self):
        self._introduced_variables = []
        self._collected_constraints = []
        self._collected_raw_constraints = []
        self._collected_extension_constraints = []  # notably, for element
        self.prefix = "aux_gb"
        self.cache = []
        self.declared = set()  # the ids of the auxiliary variables declared by the user (Var() without domain), which are always written
        # the guards of the elements whose index can be outside the list (#282): a guard is an auxiliary variable aux replacing the index
        self.guards = Node.element_guards = dict()  # (seen by Node.build()) the id of each guard -> Guard(aux or None for a list of identical integers, index, indexes of the list, rank of creation)
        self.guarded = dict()  # the id of each variable depending on guards (the guards, the values of their elements, ...) -> the ids of the guards
        self.guard_cache = dict()  # (id of the index, length of the list) -> guard
        self.guards_posted = set()  # the ids of the guards for which index == aux has been posted (the index being restricted to the list)
        self.guarded_auxiliaries = set()  # the ids of the auxiliary variables of guarded constants and guarded terms (#298)
        self.guard_tables = dict()  # the id of each guard -> the variable equal to its index, aux being functionally defined by a table
        self.covered = set()  # the ids of the nodes already in the scope of the conditions of their guards (below a negation)

    def new_var(self, *args):
        dom = args[0] if len(args) == 1 and isinstance(args[0], Domain) else Domain(*args)
        assert dom.type == TypeVar.INTEGER
        index = len(self._introduced_variables)
        name = self.prefix + "[" + str(index) + "]"
        aux = VariableInteger(name, dom)
        Variable.name2obj[name] = aux
        if index == 0:
            self._introduced_variables = EVarArray([aux], self.prefix, self.prefix + "[i] is the ith auxiliary variable having been automatically introduced")
        else:
            self._introduced_variables.extend_with(aux)
        return aux

    def __clear(self):
        self._introduced_variables = []
        self._collected_constraints = []
        self.cache = []

    def __replace(self, replaced_element, dom, *, systematically_append_obj=True):
        aux = self.new_var(dom)
        if systematically_append_obj or replaced_element:
            self._collected_constraints.append((replaced_element, aux))
        return aux

    def n_introduced_variables(self):
        return len(self._introduced_variables)

    def replace_partial_constraint(self, pc):
        assert isinstance(pc, PartialConstraint)
        if isinstance(pc.constraint, (ConstraintMaximumArg, ConstraintMinimumArg)) and len(pc.constraint.attributes) == 0:
            # with rank any, the index is not unique when several terms take the extremum: it cannot be the value of an auxiliary variable
            name, value = ("MaximumArg", "largest") if isinstance(pc.constraint, ConstraintMaximumArg) else ("MinimumArg", "smallest")
            error(name + "() without rank (or with TypeRank.ANY) has no single value when several terms take the " + value + " value: it cannot be "
                  "a term of an expression; give rank=TypeRank.FIRST or rank=TypeRank.LAST, or subject it directly to a condition, "
                  "as in " + name + "(x) == y")
        if isinstance(pc.constraint, ConstraintSum) and len(pc.constraint.arguments[TypeCtrArg.LIST].content) == 1:
            # a sum of one term replaced by an auxiliary variable (as in 5 // (x[:1] * [3]) or in a logical expression) is defined by an intension,
            # and not by a sum of one term with the condition (eq,aux): a sum of one term is only posted directly compared with 'in' or 'not in' (#208)
            term = pc.constraint.to_terms()[0]
            return term if isinstance(term, Variable) else self.replace_node(term)
        if not options.dont_use_aux_cache:
            for c, x in self.cache:
                if pc.constraint.equal_except_condition(c):
                    # if functions.protect().execute(pc.constraint.equal_except_condition(c)):
                    # if functions.protect().execute(pc.constraint == c):
                    return x
        else:  # partial use
            if len(self.cache) > 0:
                c, x = self.cache[0]
                if pc.constraint.equal_except_condition(c):
                    return x
            if len(self.cache) > 1:
                c, x = self.cache[-1]
                if pc.constraint.equal_except_condition(c):
                    return x

        if isinstance(pc.constraint, (ConstraintMinimum, ConstraintMaximum)):
            values = possible_range(pc.constraint.all_possible_values())
        else:
            values = range(pc.constraint.min_possible_value(), pc.constraint.max_possible_value() + 1)
        aux = self.inherit_guards(self.__replace(pc, Domain(values)), pc.constraint)
        self.cache.append((pc.constraint, aux))
        return aux

    def replace_scalar_product(self, sp):
        assert isinstance(sp, ScalarProduct)
        return self.replace_partial_constraint(PartialConstraint(ConstraintSum(sp.variables, sp.coeffs, None)))

    def replace_constraint_with_condition(self, cc):
        assert isinstance(cc, ECtr) and isinstance(cc.constraint, ConstraintWithCondition)
        c = cc.constraint.copy()  # the constraint can also be posted directly, or used elsewhere (#306)
        cond = c.arguments[TypeCtrArg.CONDITION].content
        op, k = cond.operator, cond.right_operand()
        aux = self.inherit_guards(self.new_var(range(c.min_possible_value(), c.max_possible_value() + 1)), c)
        c.set_condition(TypeConditionOperator.EQ, aux)
        self._collected_raw_constraints.append(ECtr(c))
        return functions.expr(op, aux, k)

    def replace_node(self, node, *, values=None):
        assert isinstance(node, Node)
        if values is None:  # otherwise, for the moment, this parameter is used when this is a range for an Element constraint
            values = node.possible_values()
            values = {v for v in values} if len(values) <= 2 else values  # in order to avoid having a range for just 1 or 2 values
        return self.inherit_guards(self.__replace(node, Domain(values)), node)

    def replace_nodes(self, nodes, *, values=None):
        assert isinstance(nodes, list)
        for i, node in enumerate(nodes):
            nodes[i] = self.replace_node(node, values=values) if isinstance(node, Node) else node
        return nodes

    def replace_partial_constraint_and_constraint_with_condition_and_possibly_node(self, term, *, node_too=False, int_too=False, values=None):
        # TODO: for the moment, values is only used for a node
        if isinstance(term, PartialConstraint):
            return self.replace_partial_constraint(term)
        if isinstance(term, ECtr):
            return self.replace_constraint_with_condition(term)
        if node_too and isinstance(term, Node):
            return self.replace_node(term, values=values)
        if isinstance(term, ConstraintDummyConstant):
            return self.replace_int(term.val)
        if int_too and isinstance(term, int):
            return self.replace_int(term)
        return term

    def replace_partial_constraints_and_constraints_with_condition_and_possibly_nodes(self, terms, *, nodes_too=False, int_too=False, values=None):
        assert isinstance(terms, list)
        for i, term in enumerate(terms):
            terms[i] = self.replace_partial_constraint_and_constraint_with_condition_and_possibly_node(term, node_too=nodes_too, int_too=int_too, values=values)
        return terms

    def replace_element_index(self, length, index):
        # an index (a variable or an expression) that can take values outside the indexes 0..length-1 of the list is replaced by a guard: an
        # auxiliary variable aux whose domain is the indexes; nothing is posted here (see handle_guards()); an expression taking only indexes is
        # replaced by an auxiliary variable too (None is returned for such a variable)
        assert isinstance(index, (Variable, Node))
        outside = values_outside_indexes(index, length)
        if len(outside) == 0:
            return self.replace_node(index, values=range(length)) if isinstance(index, Node) else None
        key = (id(index), length)
        if key in self.guard_cache:
            return self.guard_cache[key]
        self._warning_index_outside(index, length, outside)
        inside = None if isinstance(index, Node) else {v for v in index.dom if 0 <= v < length}
        values = possible_range(inside) if inside else range(length)  # all the indexes for an expression, or for an index never in the list
        aux = self.new_var(values)
        self.guards[aux.id] = Guard(aux, index, values, len(self.guards))
        self.guarded[aux.id] = frozenset([aux.id]) | self.guards_of(index)  # an index may depend itself on guards (as in x[y[i]])
        self.guard_cache[key] = aux
        return aux

    def identical_index_guards(self, length, index):
        # returns the guards (ids) of the index of a list of identical integers (or rows), the constant (or the row) being only defined when the
        # index is in the list; there is no element, and so no auxiliary variable for the index (a guard is then simply an id)
        assert isinstance(index, Variable)
        outside = values_outside_indexes(index, length)
        if len(outside) == 0:
            return self.guards_of(index)  # the index may depend on guards (as in c[k + 1], k + 1 being replaced by a guard)
        key = (id(index), length, "identical")
        if key not in self.guard_cache:
            self._warning_index_outside(index, length, outside)
            g = "guard" + str(len(self.guards))
            # all the indexes when the index can never be in the list (the condition never holds)
            self.guards[g] = Guard(None, index, [v for v in index.dom if 0 <= v < length] or list(range(length)), len(self.guards))
            self.guard_cache[key] = g
        return self.guards_of(index) | {self.guard_cache[key]}

    def _warning_index_outside(self, index, length, outside):
        if options.force_element_index:
            return
        values = index.dom.all_values() if isinstance(index, Variable) else index.possible_values()
        if len(outside) == len(values):  # outside being the values of the index outside 0..length-1, all of them are outside
            warning("The index " + str(index) + " of an element can never be an index of the list (0.." + str(length - 1) + "): the element never "
                    "holds, and posted directly, it makes the model unsatisfiable (give -force_element_index to avoid this warning)",
                    "element_index_never")
        else:
            warning("The index " + str(index) + " of an element can take values outside the indexes 0.." + str(length - 1) + " of the list ("
                    + ", ".join(str(v) for v in outside[:3]) + (", ..." if len(outside) > 3 else "") + "): the element does not hold for "
                    "these values, and posted directly, it restricts its index to the list (give -force_element_index to avoid this warning)",
                    "element_index_outside")

    def guards_of(self, obj):
        # returns the ids of the guards on which the specified object (variable, node, constraint, list) depends
        if len(self.guards) == 0:  # no index can be outside its list in the model (the usual case)
            return frozenset()
        extra = getattr(obj, "extra_guards", None) or getattr(getattr(obj, "constraint", None), "extra_guards", ())  # from a row of identical rows
        # the covered nodes do not depend on their guards anymore: their conditions are already in them
        return frozenset().union(*(self.guarded[x.id] for x in _variables_of(obj, self.covered) if x.id in self.guarded), extra)

    def inherit_guards(self, aux, obj):
        # the auxiliary variable aux, replacing the object obj, depends on the guards of obj
        if len(self.guards) > 0 and len(guards := self.guards_of(obj)) > 0:
            self.guarded[aux.id] = self.guarded.get(aux.id, frozenset()) | guards
        return aux

    def guarded_constant(self, value, guards):
        # a constant (an integer of a list of identical integers) that is only defined when the guards (ids) hold
        aux = self.inherit_guards(self.new_var(value), _Guarded(guards))
        self.guarded_auxiliaries.add(aux.id)
        return aux

    def guarded_term(self, term, guards):
        # a variable that is only defined when the guards (ids) hold, as the term of a list of one term whose index can be outside the list (#298):
        # an auxiliary variable aux, term == aux being posted with the auxiliary constraints
        aux = self.inherit_guards(self.new_var(term.dom.all_values()), _Guarded(frozenset(guards) | self.guards_of(term)))
        self._collected_constraints.append((term, aux))
        self.guarded_auxiliaries.add(aux.id)
        return aux

    def with_guards(self, res, guards):
        # what is taken from a row of a matrix of identical rows (or of a list or a matrix of one term, row or column, #298) whose index can be outside
        # the matrix depends on the guards (ids) of this index
        if len(guards) == 0:
            return res
        if isinstance(res, (int, ConstraintDummyConstant)):
            return self.guarded_constant(res if isinstance(res, int) else res.val, guards)
        if isinstance(res, PartialConstraint):
            res.constraint.extra_guards = getattr(res.constraint, "extra_guards", frozenset()) | guards
        elif isinstance(res, Variable):
            if res.id not in self.guarded_auxiliaries:  # a variable of the model (from a row of variables, #298)
                return self.guarded_term(res, guards)
            self.guarded[res.id] |= guards  # a guarded constant (or term), just introduced
        return res

    def post_guard(self, g):
        # the element is posted directly: its index is restricted to the list by index == aux
        if g in self.guards_posted:
            return
        self.guards_posted.add(g)
        aux, index, indexes, _ = self.guards[g]
        if aux is None:  # the index of a list of identical integers (or rows)
            functions.satisfy(functions.belong(index, indexes), no_comment_tags_extraction=True)
        elif isinstance(index, Variable):
            functions.satisfy(index == aux, no_comment_tags_extraction=True)
        else:
            self._collected_constraints.append((index, aux))  # as for replace_node(), index == aux is posted with the auxiliary constraints

    def cover(self, node):
        # the subexpressions of the node (built by a negation) are in the scope of the conditions of their guards
        if len(self.guards) > 0 and isinstance(node, Node):
            self.covered.update(id(n) for n in node.all_nodes_satisfying(lambda r: True))
        return node

    def own_context(self, term):
        # a Boolean expression used as a term of a count or of a sum is its own Boolean context, as in MiniZinc (bool2int): an element whose index
        # is outside the list only makes this term false, and the term does not depend on the guards anymore (#284)
        if not isinstance(term, Node) or not term.type.is_predicate_operator() or id(term) in self.covered or len(self.guards_of(term)) == 0:
            return term
        return self.cover(self.handle_guards(term, positive=False))

    def ordered(self, guards):
        # the guards in the order of their creation, so that the generated file is always the same
        return sorted(guards, key=lambda g: self.guards[g].rank)

    def post_guards_of(self, obj):
        for g in self.ordered(self.guards_of(obj)):
            self.post_guard(g)

    def guard_condition(self, g):
        # the condition of the element in a logical expression: its index is in the list; aux is then equal to the index, by a table (aux is
        # equal to its smallest value otherwise)
        aux, index, indexes, _ = self.guards[g]
        if aux is None:  # the index of a list of identical integers (or rows): no element, and so no table
            return functions.belong(index, indexes)
        if g not in self.guard_tables:
            var = index if isinstance(index, Variable) else self.replace_node(index)
            table = sorted((v, v if v in indexes else indexes[0]) for v in var.dom)
            self._collected_raw_constraints.append(functions._Extension(scope=[var, aux], table=table))
            self.guard_tables[g] = var
        return functions.belong(self.guard_tables[g], indexes)  # for an expression, the variable equal to it

    def handle_guards(self, arg, positive=True):
        # an argument of satisfy() (or an objective) whose elements can have an index outside their lists (#282): an element posted directly, or in
        # a conjunction posted directly, restricts its index to the list (index == aux is posted); in a logical expression, an element whose index
        # is outside the list does not hold: the smallest subexpression containing it, below the logical operators, becomes (index in list) & ...
        if len(self.guards) == 0 or id(arg) in self.covered:
            return arg
        if isinstance(arg, (list, tuple, set, frozenset)):  # a tuple or a set can be given in a list of satisfy()
            return [self.handle_guards(a, positive) for a in arg]
        if isinstance(arg, Node):
            t = arg.type
            logical = t in (TypeNode.OR, TypeNode.NOT, TypeNode.XOR, TypeNode.IFF, TypeNode.IMP, TypeNode.IF) or (t == TypeNode.AND and not positive) or (
                    t.is_relational_operator() and any(s.type.is_predicate_operator() for s in arg.cnt) and all(_boolean(s) for s in arg.cnt))
            # the last case is a comparison of Boolean expressions, as (x[i] == 2) == (v == 1) or b == conjunction(...) for a 0/1 variable b
            if logical or t == TypeNode.AND:
                sons = [self.handle_guards(s, positive and not logical) for s in arg.cnt]
                return arg if all(s1 is s2 for s1, s2 in zip(sons, arg.cnt)) else Node(t, sons)
        guards = self.guards_of(arg)
        if len(guards) > 0 and isinstance(arg, (Node, Variable)) and not positive:
            # a copy of the node, which can be covered without covering the node itself (that can also be posted directly, as p in satisfy(p, ~p | q))
            return Node.build(TypeNode.AND, *[self.guard_condition(g) for g in self.ordered(guards)], arg.copy() if isinstance(arg, Node) else arg)
        for g in self.ordered(guards):
            self.post_guard(g)
        return arg

    def replace_int(self, v):
        assert isinstance(v, (int, ConstraintDummyConstant))
        v = v.val if isinstance(v, ConstraintDummyConstant) else v
        # if v in _Auxiliary.cache_ints:  # for the moment, we do not use it because it may cause some problems with some constraints (similar variables)
        #     return _Auxiliary.cache_ints[v]
        aux = self.new_var(v)
        # _Auxiliary.cache_ints[v] = aux
        return aux

    def replace_ints(self, lst):
        return curser.cp_array(self.replace_int(v) if isinstance(v, int) else v for v in lst)

    def normalize_list(self, lst):
        return curser.ListVar([v if isinstance(v, Variable) else self.replace_int(v) if isinstance(v, int) else self.replace_node(v) for v in lst])

    def collect_table(self, index, aux, table):
        self._collected_extension_constraints.append((index, aux, table))

    def get_collected_and_clear(self):
        t = self._collected_constraints
        self._collected_constraints = []
        return t

    def get_collected_raw_and_clear(self):
        t = self._collected_raw_constraints
        self._collected_raw_constraints = []
        return t

    def get_collected_extension_and_clear(self):
        t = self._collected_extension_constraints
        self._collected_extension_constraints = []
        return t


def _boolean(node):  # a Boolean expression, a 0/1 variable or the integer 0 or 1
    return node.type.is_predicate_operator() or (node.type == TypeNode.VAR and node.cnt.dom.is_binary()) or (
            node.type == TypeNode.INT and node.cnt in (0, 1))


Guard = namedtuple("Guard", "aux index values rank")  # aux is None for the index of a list of identical integers


class _Guarded:  # an object only depending on guards
    def __init__(self, guards):
        self.extra_guards = frozenset(guards)


def _variables_of(obj, skipped=()):
    # the variables involved in the specified object (variable, node, constraint, condition, list), except in the nodes whose ids are skipped
    if isinstance(obj, Variable):
        return [obj]
    if isinstance(obj, Node):
        if len(skipped) == 0:
            return obj.list_of_vars()
        if id(obj) in skipped:
            return []
        return ([obj.cnt] if obj.type == TypeNode.VAR else []) if obj.is_leaf() else [x for s in obj.cnt for x in _variables_of(s, skipped)]
    if isinstance(obj, (ECtr, PartialConstraint)):
        return _variables_of(obj.constraint, skipped)
    if isinstance(obj, Constraint):
        t = [_variables_of(a.content if a.variables is None else a.variables, skipped) for a in obj.arguments.values() if a is not None]
        return [x for l in t for x in l]
    if isinstance(obj, Condition):
        return _variables_of(obj.right_operand(), skipped)
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [x for v in obj for x in _variables_of(v, skipped)]
    return []


def values_outside_indexes(index, length):
    """Returns the values that the index (a variable or an expression) of an element can take outside the indexes 0..length-1 of the list."""
    if isinstance(index, Variable):
        if index.dom.smallest_value() >= 0 and index.dom.greatest_value() < length:  # the usual case, without iterating over the domain
            return []
        values = index.dom
    else:
        values = index.possible_values()
        if isinstance(values, range) and values.start >= 0 and values.stop <= length:
            return []
    return [v for v in values if not 0 <= v < length]


def auxiliary():
    if not hasattr(auxiliary, "obj") or auxiliary.obj is None:
        auxiliary.obj = _Auxiliary()
    return auxiliary.obj


def value_of_constraint(c):
    # the 0/1 value of a constraint (as x[i] == 2, i being a variable) that is an operand of an arithmetic operator, or a term of a scalar product,
    # as for any Boolean expression (bool2int in MiniZinc): the expression (or the 0/1 variable) replacing it in a logical expression (#304)
    assert isinstance(c, ECtr)
    value = global_indirection(c.constraint)
    if value is None:  # option -use_meta
        error("A constraint " + str(c.constraint.name) + " cannot be an operand of an arithmetic operator with the option -use_meta (which builds "
              "meta-constraints instead of expressions)")
    return value.val if isinstance(value, ConstraintDummyConstant) else auxiliary().own_context(value)


def global_indirection(c):
    pc = None
    if options.use_meta:
        return None  # to force using meta-constraints
    if isinstance(c, ConstraintInstantiation):  # we transform an instantiation into a conjunction (Node)
        return c.to_intension()
    if isinstance(c, ConstraintRefutation):  # we transform a refutation into a conjunction (Node)
        return c.to_intension()
    if isinstance(c, (ConstraintOrdered, ConstraintLex, ConstraintLexMatrix, ConstraintPrecedence, ConstraintCardinality)):
        return c.to_intension()
    if isinstance(c, ConstraintWithCondition):
        reif = next((attribute for attribute in c.attributes if attribute[0] == TypeXML.REIFIED_BY), None)
        if reif is not None:
            if not getattr(c, "reification_posted", False):  # the reified constraint is posted (once), its 0/1 variable being used instead
                c.reification_posted = True
                auxiliary()._collected_raw_constraints.append(ECtr(c))
            return Variable.name2obj.get(reif[1], reif[1])  # the 0/1 variable involved in the reification
        c = c.copy()  # the constraint can also be posted directly, or used elsewhere (#306)
        condition = c.arguments[TypeCtrArg.CONDITION].content
        c.arguments[TypeCtrArg.CONDITION] = None
        pc = PartialConstraint(c)
        if isinstance(c, ConstraintElement):
            index = c.arguments[TypeCtrArg.INDEX].content
            length = len(c.arguments[TypeCtrArg.LIST].content)
            aux = auxiliary().replace_element_index(length, index)
            if aux:  # this is the case when we need another variable to have a correct indexing
                c.arguments[TypeCtrArg.INDEX] = copy.copy(c.arguments[TypeCtrArg.INDEX])
                c.arguments[TypeCtrArg.INDEX].content = aux
    else:
        if isinstance(c, ConstraintAllDifferent):
            lst = c.arguments[TypeCtrArg.LIST].content
            excepting = c.arguments[TypeCtrArg.EXCEPT].content
            pc = PartialConstraint(ConstraintNValues(lst, None, None))  # the number of distinct values, without excepting
            condition = Condition.build_condition((TypeConditionOperator.GE, len(lst)))  # (equivalent to eq, as NValues(X) <= |X|)
            if excepting is not None:
                # the terms are all different, except those taking a value v of excepting, which can be repeated: as the number n of distinct values
                # counts v once, n + sum of max(count(v) - 1, 0) over the values v of excepting must be the number of terms; this sum being never greater
                # than the number of terms, the comparison ge is used (equivalent to eq, and cheaper to filter)
                n = auxiliary().replace_partial_constraint(pc)
                extra = []
                for v in excepting:
                    k = functions.Count(lst, value=v)  # the constant 0 when no term can take v (#193)
                    if not isinstance(k, ConstraintDummyConstant):
                        k = auxiliary().replace_partial_constraint(k) if isinstance(k, PartialConstraint) else k
                        extra.append(Node.build(TypeNode.MAX, Node.build(TypeNode.SUB, k, 1), 0))
                return Node.build(TypeNode.GE, Node.build(TypeNode.ADD, n, *extra) if len(extra) > 0 else n, len(lst))
        elif isinstance(c, ConstraintAllEqual):
            mode = 0  # TODO hard coding ; which is the best way?
            if mode == 0:
                t = c.arguments[TypeCtrArg.LIST].content
                if len(t) <= 1:
                    return ConstraintDummyConstant(1)
                return Node.build(TypeConditionOperator.EQ, t)
                # return auxiliary().replace_node(Node.build(TypeConditionOperator.EQ, t), values=(0, 1))
                # functions.satisfy(aux == Node.build(TypeConditionOperator.EQ, t))  # functions.conjunction(t[0] == t[i] for i in range(1, len(t))))
            elif mode == 1:
                pc = PartialConstraint(ConstraintNValues(c.arguments[TypeCtrArg.LIST].content, None, None))
                condition = Condition.build_condition((TypeConditionOperator.EQ, 1))
            # elif mode == 2:   TODO using a reified table here ? (see paper by O. Lhomme)
        elif isinstance(c, ConstraintExtension):
            lst = c.arguments[TypeCtrArg.LIST].content
            assert isinstance(lst, (tuple, list)) and all(isinstance(x, VariableInteger) for x in lst)
            assert TypeCtrArg.SUPPORTS in c.arguments  # for the moment
            table = c.arguments[TypeCtrArg.SUPPORTS].content
            assert c.original_small_ordinary_table is not None
            var = auxiliary().inherit_guards(auxiliary().new_var(0, 1), lst)
            auxiliary().collect_table(lst, var, to_reified_ordinary_table(c.original_small_ordinary_table, [x.dom for x in lst]))
            return var
    if pc is None:
        # no solver handles the meta-constraints (Or, And, Not, Xor, Iff, ...), which are only built when they are explicitly asked for (#239)
        error("A constraint " + str(c.name) + " cannot be in a logical expression: it cannot be replaced by an expression, and the meta-constraints "
              "(that are needed) are not handled by the solvers; post it separately, or use the option -use_meta (or meta=True) to build a "
              "meta-constraint anyway")
    aux = auxiliary().replace_partial_constraint(pc)
    if isinstance(condition, (ConditionInterval, ConditionSet)):  # in or notin, written with a set in an expression
        values = range(condition.min, condition.max + 1) if isinstance(condition, ConditionInterval) else condition.t
        return functions.belong(aux, values) if condition.operator == TypeConditionOperator.IN else functions.not_belong(aux, values)
    return Node.build(condition.operator, aux, condition.right_operand())


def manage_global_indirection(*args, also_pc=False):
    if len(args) == 1 and isinstance(args[0], (tuple, list)):
        args = args[0]
    assert len(args) >= 1
    if any(isinstance(arg, EMetaCtr) for arg in args):
        return None

    msg = ("A subexpression node is evaluated as a Boolean (False or True)" +
           "\n\tIt is likely a problem with the use of logical operators" +
           "\n\tFor example, you must write (x[0] == x[1])  | (x[0] == x[2]) instead of (x[0] == x[1])  or (x[0] == x[2])" +
           "\n\tIt is also possible that you write: If(cond, Then=...) while cond being not constraint-based" +
           "\n\t  that is, not involving a variable of the model; and this may be problematic in some situations." +
           "\n\tSee also the end of section about constraint Intension in chapter 'Twenty popular constraints' of the guide\n")

    t = []
    for arg in args:
        if arg is None:
            continue
        if arg is True:  # means that we must have a unary subexpression of the form 'x in S' in a more general expression, or a table constraint to be reified
            error_if(len(curser.queue_in) == 0, msg)
            (table, scp) = curser.queue_in.pop()
            if not options.use_meta and hasattr(table, "transitions"):  # an automaton or an MDD (#239)
                error("A constraint " + ("regular" if type(table).__name__ == "Automaton" else "mdd") + " cannot be in a logical expression: it cannot be "
                      "replaced by an expression, and the meta-constraints (that are needed) are not handled by the solvers; post it separately")
            if isinstance(scp, ConstraintDummyConstant):  # a constant (as the count of no term) in a set of values
                arg = int(scp.val in table)
            elif isinstance(scp, (tuple, list)):
                assert all(isinstance(x, VariableInteger) for x in scp)
                var = auxiliary().new_var(0, 1)
                auxiliary().collect_table(scp, var, to_reified_ordinary_table(table, [x.dom for x in scp]))
                arg = var
            elif isinstance(scp, int):
                assert is_1d_list(table, Variable)
                arg = functions.disjunction(x == scp for x in table if x)
            elif isinstance(scp, PartialConstraint) and isinstance(scp.constraint, ConstraintCumulative):  # decomposed (#354)
                arg = scp.is_in(table).to_node()
            else:
                # unary table constraint transformed into an intensional expression/tree
                arg = functions.belong(scp, table)
        elif arg is False:  # means that we must have in a more general expression:
            # either a unary subexpression of the form 'x not in S'
            # or a nogood of the form x != t where x a list of variables and t a list of values
            # or an expression of the form 'v not in X'
            # TODO to be extended with reified non unary tables
            error_if(len(curser.queue_in) == 0, msg)
            (table, scp) = curser.queue_in.pop()
            if isinstance(scp, ConstraintDummyConstant):  # a constant (as the count of no term) not in a set of values
                arg = int(scp.val not in table)
            elif isinstance(scp, list) and len(scp) > 1 and isinstance(table, list) and len(table) == 1:
                assert len(scp) == len(table[0])
                arg = functions.disjunction(scp[i] != table[0][i] for i in range(len(scp)))
            elif isinstance(scp, int):
                assert is_1d_list(table, Variable)
                arg = functions.conjunction(x != scp for x in table if x)
            elif isinstance(scp, PartialConstraint) and isinstance(scp.constraint, ConstraintCumulative):  # decomposed (#354)
                arg = scp.is_not_in(table).to_node()
            else:
                arg = functions.not_belong(scp, table)
        elif isinstance(arg, Decomposition):
            arg = arg.to_node()
        elif isinstance(arg, ECtr):
            gi = global_indirection(arg.constraint)
            if gi is None:
                return None
            arg = gi
        elif also_pc and isinstance(arg, PartialConstraint):
            arg = auxiliary().replace_partial_constraint(arg)
        t.append(arg.val if isinstance(arg, ConstraintDummyConstant) else arg)
    return t  # tuple(t)  # with tuple, there is a problem in some cases (seems to be the fact that lists are expected when building some constraints
