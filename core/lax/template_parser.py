import ast
import operator
import re
from collections.abc import Mapping
from typing import Any, Dict, List, Union
# """
# 模板引擎使用示例

# 基础用法:
# 1. 简单变量替换: {{variable}}
# 2. 条件判断: {% if condition %}...{% endif %}
# 3. 循环结构: {% for item in items %}...{% endfor %}
# """
class TemplateParser:
    """A lightweight template engine supporting variables, conditions and loops."""
    
    def __init__(self, template: str):
        """Initialize the template parser with a template string."""
        self.template = template
        self.compiled = None
        self.custom_functions = {}
        
    def register_function(self, name: str, func: callable) -> None:
        """
        Register a custom function to be available in template expressions.
        
        Args:
            name: The name to use in templates
            func: The function to register
        """
        self.custom_functions[name] = func
        
    def register_functions(self, functions: Dict[str, callable]) -> None:
        """
        Register multiple custom functions at once.
        
        Args:
            functions: Dictionary of function names to functions
        """
        self.custom_functions.update(functions)

    def compile_template(self) -> None:
        """Compile the template into an intermediate representation."""
        # Split template into static parts and control blocks
        pattern = re.compile(
            r'(\{\%.*?\%\})|'  # control blocks {% ... %}
            r'(\{\{.*?\}\})'    # variables {{ ... }}
        )
        self.compiled = pattern.split(self.template)
        
    def render(self, context: Dict[str, Any]) -> str:
        """
        Render the template with the given context.
        
        Args:
            context: A dictionary containing variables for template rendering
            
        Returns:
            The rendered template as a string
        """
        # Security check: validate context keys
        for key in context.keys():
            if not isinstance(key, str) or not key.isidentifier():
                raise ValueError(f"Invalid context key: {key}. Keys must be valid Python identifiers")
        
        if self.compiled is None:
            self.compile_template()
            
        output = []
        i = 0
        while i < len(self.compiled):
            part = self.compiled[i]
            
            if part is None:
                i += 1
                continue
                
            # Handle static text (preserve original formatting)
            if not (part.startswith('{{') or part.startswith('{%')):
                output.append(part)
                i += 1
                continue
                
            # 所有变量与表达式统一走 AST 白名单求值，禁止 eval/exec。
            if part.startswith('{{') and part.endswith('}}'):
                var_expr = part[2:-2].strip()
                try:
                    result = self._evaluate_expression(var_expr, context)
                    output.append('' if result is None else str(result))
                except Exception as e:
                    output.append(f'[Error: {str(e)}]')
                i += 1
                
            # Handle control blocks {% ... %}
            elif part.startswith('{%') and part.endswith('%}'):
                block = part[2:-2].strip()
                
                # Handle if condition
                if block.startswith('if '):
                    condition = block[3:].strip()
                    result, updated_context = self._evaluate_condition(condition, context)
                    # Merge all variables except special ones and functions
                    for k, v in updated_context.items():
                        if not k.startswith('__') and k not in self.custom_functions:
                            # Only update context if the key doesn't exist or was modified
                            if k not in context or context[k] != v:
                                context[k] = v
                    # Ensure final_price is available in context if it was calculated
                    if 'final_price' in updated_context:
                        context['final_price'] = updated_context['final_price']
                    
                    # Find matching endif using helper method
                    endif_idx = self._skip_control_block(i, 'if', 'endif')
                    if endif_idx == len(self.compiled):
                        i += 1
                        continue
                    
                    # Find else if exists
                    else_idx = -1
                    for j in range(i+1, endif_idx):
                        part = self.compiled[j]
                        if isinstance(part, str) and part.strip() in ('{% else %}', 'else'):
                            else_idx = j
                            break
                    
                    # Process the appropriate block
                    if result:
                        # Process if block (from current position to else or endif)
                        end_idx = else_idx if else_idx != -1 else endif_idx
                        if_content = self.compiled[i+1:end_idx]
                        
                        if_parser = TemplateParser('')
                        if_parser.compiled = if_content
                        rendered = if_parser.render(context)
                        output.append(rendered)
                    elif else_idx != -1:
                        # Process else block
                        else_content = self.compiled[else_idx+1:endif_idx]
                        
                        else_parser = TemplateParser('')
                        else_parser.compiled = else_content
                        rendered = else_parser.render(context)
                        output.append(rendered)
                    
                    # Skip to after endif
                    i = endif_idx + 1
                    continue
                    
                # Handle for loop
                elif block.startswith('for ') and ' in ' in block:
                    loop_var, iterable = self._parse_for_block(block)
                    items = self._get_iterable(iterable, context)
                    
                    # Collect loop content (handle nested loops)
                    loop_content = []
                    j = i + 1
                    endfor_idx = j
                    nested_loop_depth = 1  # Track nested loop depth
                    while j < len(self.compiled):
                        inner_part = self.compiled[j]
                        if isinstance(inner_part, str):
                            # Check for nested for loops
                            if inner_part.startswith('{% for ') and ' in ' in inner_part:
                                nested_loop_depth += 1
                            elif inner_part.startswith('{% endfor %}'):
                                nested_loop_depth -= 1
                                if nested_loop_depth == 0:
                                    endfor_idx = j
                                    break
                        loop_content.append(str(inner_part) if inner_part else '')
                        j += 1
                        
                    # Render loop with preserved formatting and indentation
                    loop_output = []
                    total_items = len(items)
                    
                    # Get the indentation level from the template
                    for_line = self.compiled[i]
                    indent = ''
                    if isinstance(for_line, str):
                        indent_match = re.match(r'^(\s*)', for_line)
                        if indent_match:
                            indent = indent_match.group(1)
                    
                    # Define DictWrapper class for wrapping dicts in loops
                    class DictWrapper:
                        def __init__(self, obj):
                            self._obj = obj
                        def __getattr__(self, name):
                            if isinstance(self._obj, dict):
                                value = self._obj.get(name, None)
                                # Recursively wrap nested dicts
                                if isinstance(value, dict):
                                    return DictWrapper(value)
                                elif isinstance(value, list):
                                    return [DictWrapper(item) if isinstance(item, dict) else item for item in value]
                                return value
                            return getattr(self._obj, name, None)
                    
                    for item_idx, item in enumerate(items):
                        loop_context = context.copy()
                        # Wrap dict items with DictWrapper to support dot notation
                        if isinstance(item, dict):
                            loop_context[loop_var] = DictWrapper(item)
                        else:
                            loop_context[loop_var] = item
                        
                        # Add loop variable with iteration info
                        loop_context['loop'] = {
                            'index': item_idx + 1,
                            'index0': item_idx,
                            'first': item_idx == 0,
                            'last': item_idx == total_items - 1,
                            'length': total_items,
                            'parentloop': context.get('loop')  # Save parent loop context
                        }
                        
                        # Render loop content with current item
                        # Use _render_parts to handle nested loops and conditions recursively
                        rendered_item = self._render_parts(loop_content, loop_context)
                        loop_output.append(rendered_item)
                    
                    if loop_output:
                        # Join all loop items with newlines and add to output
                        loop_result = '\n'.join(loop_output)
                        output.append(loop_result)
                    else:
                        # print("DEBUG - No loop output generated")
                        pass
                    
                    # Skip to end of loop
                    i = endfor_idx + 1
                    
                # Handle endif/endfor
                elif block in ('endif', 'endfor'):
                    i += 1
                    
                else:
                    i += 1
                    
            # Static text
            else:
                output.append(str(part) if part else '')
                i += 1
                
        # Clean up the output by removing excessive newlines
        result = ''.join(output)
        return self._clean_output(result)
    
    _SAFE_BUILTINS = {
        'None': None, 'True': True, 'False': False,
        'bool': bool, 'int': int, 'float': float, 'str': str,
        'list': list, 'dict': dict, 'tuple': tuple, 'len': len,
        'sum': sum, 'min': min, 'max': max, 'abs': abs, 'round': round,
        'isinstance': isinstance,
    }
    _SAFE_METHODS = {
        'join', 'lower', 'upper', 'strip', 'lstrip', 'rstrip', 'replace',
        'startswith', 'endswith', 'split', 'rsplit', 'get', 'keys',
        'values', 'items', 'count', 'index', 'find', 'rfind',
    }
    _BIN_OPS = {
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
    }
    _CMP_OPS = {
        ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
        ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
        ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
        ast.Is: operator.is_, ast.IsNot: operator.is_not,
    }

    def _get_safe_globals(self) -> Dict[str, Any]:
        """返回模板表达式可用的内置函数白名单。"""
        return dict(self._SAFE_BUILTINS)

    def _evaluate_expression(self, expr: str, context: Dict[str, Any]):
        """用 AST 白名单求值，绝不调用 Python eval/exec。"""
        if not isinstance(expr, str):
            raise TypeError("表达式必须是字符串")
        expr = expr.strip()
        if expr.startswith('='):
            expr = expr[1:].strip()
        if not expr:
            return ''
        if len(expr) > 4096:
            raise ValueError("表达式过长")
        tree = ast.parse(expr, mode='eval')
        if sum(1 for _ in ast.walk(tree)) > 256:
            raise ValueError("表达式过于复杂")
        return self._eval_node(tree.body, context)

    def _eval_node(self, node, context: Dict[str, Any]):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in context:
                return context[node.id]
            if node.id in self._SAFE_BUILTINS:
                return self._SAFE_BUILTINS[node.id]
            if node.id in self.custom_functions:
                return self.custom_functions[node.id]
            raise ValueError(f"未知变量: {node.id}")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith('_'):
                raise ValueError("禁止访问私有属性")
            value = self._eval_node(node.value, context)
            if hasattr(value, '_obj'):
                value = value._obj
            if isinstance(value, Mapping):
                return value.get(node.attr)
            return getattr(value, node.attr, None)
        if isinstance(node, ast.Subscript):
            value = self._eval_node(node.value, context)
            key = self._eval_node(node.slice, context)
            return value[key]
        if isinstance(node, ast.Slice):
            return slice(
                self._eval_node(node.lower, context) if node.lower else None,
                self._eval_node(node.upper, context) if node.upper else None,
                self._eval_node(node.step, context) if node.step else None,
            )
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = [self._eval_node(item, context) for item in node.elts]
            if isinstance(node, ast.List):
                return values
            if isinstance(node, ast.Tuple):
                return tuple(values)
            return set(values)
        if isinstance(node, ast.Dict):
            return {
                self._eval_node(key, context): self._eval_node(value, context)
                for key, value in zip(node.keys, node.values)
            }
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                result = True
                for value in node.values:
                    result = self._eval_node(value, context)
                    if not result:
                        return result
                return result
            if isinstance(node.op, ast.Or):
                result = False
                for value in node.values:
                    result = self._eval_node(value, context)
                    if result:
                        return result
                return result
            raise ValueError("不支持的布尔运算")
        if isinstance(node, ast.UnaryOp):
            value = self._eval_node(node.operand, context)
            if isinstance(node.op, ast.Not):
                return not value
            if isinstance(node.op, ast.USub):
                return -value
            if isinstance(node.op, ast.UAdd):
                return +value
            raise ValueError("不支持的一元运算")
        if isinstance(node, ast.BinOp):
            op = self._BIN_OPS.get(type(node.op))
            if op is None:
                raise ValueError("不支持的二元运算")
            return op(self._eval_node(node.left, context), self._eval_node(node.right, context))
        if isinstance(node, ast.Compare):
            left = self._eval_node(node.left, context)
            for op_node, comparator in zip(node.ops, node.comparators):
                op = self._CMP_OPS.get(type(op_node))
                if op is None:
                    raise ValueError("不支持的比较运算")
                right = self._eval_node(comparator, context)
                if not op(left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            branch = node.body if self._eval_node(node.test, context) else node.orelse
            return self._eval_node(branch, context)
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                name = node.func.id
                if name in self.custom_functions:
                    func = self.custom_functions[name]
                elif name in self._SAFE_BUILTINS and callable(self._SAFE_BUILTINS[name]):
                    func = self._SAFE_BUILTINS[name]
                else:
                    raise ValueError(f"不允许调用: {name}")
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr not in self._SAFE_METHODS:
                    raise ValueError(f"不允许调用方法: {node.func.attr}")
                owner = self._eval_node(node.func.value, context)
                if hasattr(owner, '_obj'):
                    owner = owner._obj
                if not isinstance(owner, (str, dict, list, tuple)):
                    raise ValueError("该方法仅允许用于内置数据类型")
                func = getattr(owner, node.func.attr)
            else:
                raise ValueError("不支持的函数调用")
            args = [self._eval_node(arg, context) for arg in node.args]
            kwargs = {}
            for keyword in node.keywords:
                if keyword.arg is None:
                    raise ValueError("不支持展开关键字参数")
                kwargs[keyword.arg] = self._eval_node(keyword.value, context)
            return func(*args, **kwargs)
        raise ValueError(f"不支持的表达式节点: {type(node).__name__}")

    def _is_safe_expression(self, expr: str) -> bool:
        """保留给调用方做快速预检；最终放行由 AST 白名单决定。"""
        try:
            self._evaluate_expression(expr, {})
            return True
        except Exception:
            return False

    def _evaluate_condition(self, condition: str, context: Dict[str, Any]) -> tuple:
        """安全求值条件，返回 (布尔结果, 原上下文)。"""
        try:
            condition = condition.strip()
            defined = re.fullmatch(r'([A-Za-z_]\w*)\s+is\s+(not\s+)?defined', condition)
            if defined:
                present = defined.group(1) in context
                return (not present if defined.group(2) else present), context
            match = re.fullmatch(r'(not\s+)?loop\.(last|first|index|index0)', condition)
            if match:
                loop_info = context.get('loop', {})
                result = bool(loop_info.get(match.group(2), False))
                return (not result if match.group(1) else result), context
            return bool(self._evaluate_expression(condition, context)), context
        except Exception:
            return False, context

    def _skip_control_block(self, start_idx: int, start_tag: str, end_tag: str) -> int:
        """Skip a control block until matching end tag is found."""
        if start_idx >= len(self.compiled):
            return len(self.compiled)
            
        depth = 1
        i = start_idx + 1
        # print(f"DEBUG - Searching for {end_tag} starting from {start_idx}")
        
        while i < len(self.compiled):
            part = self.compiled[i]
            if isinstance(part, str) and part.startswith('{%') and part.endswith('%}'):
                block = part[2:-2].strip()
                # print(f"DEBUG - Token {i}: {block} (depth={depth})")
                
                # Handle nested blocks
                if block.startswith('if ') or block.startswith('for '):
                    depth += 1
                    # print(f"DEBUG - Found nested block, depth increased to {depth}")
                elif block == end_tag:
                    depth -= 1
                    # print(f"DEBUG - Found {end_tag}, depth decreased to {depth}")
                    if depth == 0:
                        # print(f"DEBUG - Found matching {end_tag} at {i}")
                        return i
                elif block == 'else' and depth == 1:
                    # print(f"DEBUG - Found else at {i}")
                    # Don't decrease depth for else blocks
                    pass
                elif block in ['endif', 'endfor'] and depth > 1:
                    depth -= 1
                    # print(f"DEBUG - Found closing tag in nested block, depth decreased to {depth}")
            
            i += 1
        
        # print(f"DEBUG - Error: Reached end without finding matching {end_tag} (current depth: {depth})")
        # print(f"DEBUG - Last processed block: {self.compiled[i-1] if i > 0 else 'None'}")
        return len(self.compiled)

    def _clean_output(self, output: str) -> str:
        """Clean up the final output while preserving essential formatting."""
        lines = output.split('\n')
        cleaned = []
        
        for line in lines:
            # Preserve all lines including empty ones that are part of the template structure
            cleaned.append(line)
            
        # Join lines while preserving original newlines and indentation
        return '\n'.join(cleaned) 
        
    def _parse_for_block(self, block: str) -> tuple:
        """Parse a for block into loop variable and iterable parts."""
        parts = block[4:].split(' in ', 1)
        return parts[0].strip(), parts[1].strip()
        
    def _get_iterable(self, iterable: str, context: Dict[str, Any]) -> List[Any]:
        """安全获取循环可迭代对象。"""
        if iterable in context:
            value = context[iterable]
        else:
            try:
                value = self._evaluate_expression(iterable, context)
            except Exception:
                return []
        return list(value) if isinstance(value, (list, tuple)) else []

    def _render_parts(self, parts: List[Union[str, None]], context: Dict[str, Any]) -> str:
        """Render a list of template parts with the given context."""
        temp_parser = TemplateParser('')
        temp_parser.compiled = parts
        return temp_parser.render(context)


# Example usage
if __name__ == '__main__':
    template = """
    <html>
    <body>
        <h1>Hello {{ name }}!</h1>
        
        {% if show_details %}
        <div class="details">
            <p>Your details:</p>
            <ul>
                {% for item in items %}
                <li>{{ item }}</li>
                {% endfor %}
            </ul>
        </div>
        {% endif %}
    </body>
    </html>
    """
    
    context = {
        'name': 'World',
        'show_details': True,
        'items': ['Item 1', 'Item 2', 'Item 3']
    }
    
    parser = TemplateParser(template)
    result = parser.render(context)
    print(result)
    
    # 示例代码 - 自定义函数功能
    print("\n=== 自定义函数示例 ===")
    
    # 创建使用自定义函数的模板
    func_template = """
    {{= greet(name) }}
    {{= calculate(10, 20) }}
    {{= format_date(now) }}
    
    {% if 
        # 多行代码块示例
        user = context.get('user')
        premium = user.get('membership') == 'premium'
        active = user.get('is_active', False)
        __result__ = premium and active
    %}
    <p>Welcome premium user {{ user.name }}!</p>
    {% else %}
    <p>Welcome standard user {{ user.name }}!</p>
    {% endif %}
    
    {% if 
        # 带计算的代码块示例
        total = calculate(10, 20)
        discount = 0.2 if user.get('membership') == 'premium' else 0.1
        final_price = total * (1 - discount)
        __result__ = final_price > 15
    %}
    <p>Special discount applied! Final price: {{ final_price }}</p>
    {% endif %}
    """
    
    # 定义自定义函数
    def greet(name):
        return f"Hello, {name}!"
        
    def calculate(x, y):
        return x + y
        
    def format_date(dt):
        return dt.strftime("%Y-%m-%d")
        
    def is_premium_user(user):
        return user.get('membership') == 'premium'
    
    # 创建解析器并注册函数
    func_parser = TemplateParser(func_template)
    func_parser.register_function('greet', greet)
    func_parser.register_function('calculate', calculate)
    func_parser.register_function('format_date', format_date)
    func_parser.register_function('is_premium_user', is_premium_user)
    
    # 准备上下文
    from datetime import datetime
    func_context = {
        'name': 'Function User',
        'now': datetime.now(),
        'user': {
            'name': 'test_user',
            'membership': 'premium'  # 测试 premium 用户
        }
    }
    
    # 渲染并打印结果
    func_result = func_parser.render(func_context)
    print(func_result)