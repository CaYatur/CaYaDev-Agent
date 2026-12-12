"""Calculator: safe AST evaluation (no eval)."""
from __future__ import annotations

import ast
import math
import operator
import re

from .base import Tool, ToolContext, ToolResult, register_tool

_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UN = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin,
          "acos": math.acos, "atan": math.atan, "log": math.log, "log10": math.log10, "log2": math.log2,
          "exp": math.exp, "abs": abs, "round": round, "floor": math.floor, "ceil": math.ceil,
          "factorial": math.factorial, "min": min, "max": max, "radians": math.radians, "degrees": math.degrees}
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


class CalcError(Exception):
    pass


def safe_eval(expr: str) -> float | int:
    expr = (expr or "").strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    expr = re.sub(r"(?<=[\d\)])\s*x\s*(?=[\d\(])", "*", expr)
    if len(expr) > 300:
        raise CalcError("İfade çok uzun.")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise CalcError("Geçersiz matematiksel ifade.") from e

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 1000 or abs(a) > 1e100):
                raise CalcError("Üs çok büyük.")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            return _UN[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Name) and n.id in _CONSTS:
            return _CONSTS[n.id]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            args = [ev(a) for a in n.args]
            if n.func.id == "factorial" and (not args or args[0] > 500):
                raise CalcError("Faktöriyel için sayı çok büyük.")
            return _FUNCS[n.func.id](*args)
        raise CalcError("İzin verilmeyen ifade.")

    try:
        return ev(tree)
    except ZeroDivisionError as e:
        raise CalcError("Sıfıra bölme hatası.") from e
    except (OverflowError, ValueError, TypeError) as e:
        raise CalcError(f"Hesaplanamadı: {e}") from e


@register_tool
class CalculatorTool(Tool):
    name = "calculator"
    description = ("Matematiksel ifadeyi güvenli şekilde hesaplar. + - * / // % ** (veya ^), parantez, "
                   "sqrt, sin, cos, tan, log, log10, exp, abs, round, floor, ceil, factorial, pi, e desteklenir.")
    parameters = {"type": "object", "properties": {"expression": {"type": "string", "description": "Örn: (12.5*4)+sqrt(16)"}},
                  "required": ["expression"]}

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        expr = str(args.get("expression", ""))
        try:
            value = safe_eval(expr)
        except CalcError as e:
            return ToolResult(content=f"Hata: {e}", is_error=True)
        if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
            value = int(value)
        return ToolResult(content=f"{expr} = {value}")
