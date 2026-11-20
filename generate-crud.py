#!/usr/bin/env python3
"""Generate a minimal Spring MVC/Thymeleaf CRUD app from one CREATE TABLE."""

import re
import sys
from pathlib import Path

TYPES = {
    "BIGINT": "Long", "INT": "Integer", "INTEGER": "Integer", "SMALLINT": "Short",
    "TINYINT": "Byte", "VARCHAR": "String", "CHAR": "String", "TEXT": "String",
    "BOOLEAN": "Boolean", "DATE": "java.time.LocalDate", "TIMESTAMP": "java.time.LocalDateTime",
    "DATETIME": "java.time.LocalDateTime", "DECIMAL": "java.math.BigDecimal",
    "NUMERIC": "java.math.BigDecimal", "DOUBLE": "Double", "FLOAT": "Float", "REAL": "Float",
}


def pascal(name):
    result = "".join(part[:1].upper() + part[1:] for part in re.findall(r"[A-Za-z0-9]+", name))
    if not result or result[0].isdigit():
        result = "Entity" + result
    return result


def camel(name):
    result = pascal(name)
    result = result[:1].lower() + result[1:]
    if result in {"class", "public", "private", "static", "return", "new", "this", "long", "int"}:
        result += "Value"
    return result


def split_columns(body):
    result, start, depth, quote = [], 0, 0, None
    for index, char in enumerate(body):
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            result.append(body[start:index].strip())
            start = index + 1
    result.append(body[start:].strip())
    return [item for item in result if item]


def parse(schema):
    match = re.search(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w`\".]+)\s*\(", schema, re.I)
    if not match:
        raise ValueError("Kein CREATE TABLE in schema.sql gefunden.")
    table = match.group(1).split(".")[-1].strip('`"')
    start, depth, quote = match.end(), 1, None
    end = start
    while end < len(schema) and depth:
        char = schema[end]
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        end += 1
    if depth:
        raise ValueError("CREATE TABLE ist nicht vollständig.")

    columns, table_keys = [], []
    for definition in split_columns(schema[start:end - 1]):
        pk = re.match(r"(?:CONSTRAINT\s+\S+\s+)?PRIMARY\s+KEY\s*\(([^)]+)\)", definition, re.I)
        if pk:
            table_keys.extend(part.strip().strip('`"') for part in pk.group(1).split(","))
            continue
        if re.match(r"(?:CONSTRAINT|UNIQUE|FOREIGN|CHECK|KEY|INDEX)\b", definition, re.I):
            continue
        column = re.match(r"\s*([\w`\"]+)\s+([A-Za-z]+)(?:\s*\(\s*(\d+)(?:\s*,\s*(\d+))?\s*\))?(.*)$", definition, re.S)
        if not column:
            raise ValueError(f"Kann Spaltendefinition nicht lesen: {definition}")
        name = column.group(1).strip('`"')
        sql_type = column.group(2).upper()
        if sql_type not in TYPES:
            raise ValueError(f"Nicht unterstützter Datentyp {sql_type} bei {name}.")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError(f"Bitte einfache SQL-Bezeichner verwenden: {name}")
        modifiers = column.group(5).upper()
        columns.append({
            "sql": name, "java": camel(name), "type": TYPES[sql_type], "sql_type": sql_type,
            "length": column.group(3), "precision": column.group(3), "scale": column.group(4),
            "nullable": "NOT NULL" not in modifiers, "unique": bool(re.search(r"\bUNIQUE\b", modifiers)),
            "pk": bool(re.search(r"\bPRIMARY\s+KEY\b", modifiers)),
            "generated": bool(re.search(r"AUTO_INCREMENT|AUTOINCREMENT|IDENTITY|GENERATED\s+ALWAYS", modifiers)),
        })
    for col in columns:
        if col["sql"] in table_keys:
            col["pk"] = True
    keys = [col for col in columns if col["pk"]]
    if len(keys) != 1:
        raise ValueError("schema.sql muss genau eine PRIMARY KEY-Spalte enthalten.")
    if not columns:
        raise ValueError("Die Tabelle enthält keine Spalten.")
    return table, columns, keys[0]


def generate(schema_file, project, package):
    table, columns, key = parse(schema_file.read_text(encoding="utf-8"))
    entity = pascal(table)
    route = re.sub(r"[^a-zA-Z0-9-]", "-", table.lower().replace("_", "-"))
    base = project / "src/main/java" / Path(*package.split("."))
    templates = project / "src/main/resources/templates" / route
    resources = project / "src/main/resources"
    base.mkdir(parents=True, exist_ok=True)
    templates.mkdir(parents=True, exist_ok=True)

    fields, getters = [], []
    for col in columns:
        annotations = [f'name = "{col["sql"]}"']
        if not col["nullable"] or col["pk"]:
            annotations.append("nullable = false")
        if col["unique"]:
            annotations.append("unique = true")
        if col["type"] == "String" and col["length"]:
            annotations.append(f'length = {col["length"]}')
        if col["sql_type"] in {"DECIMAL", "NUMERIC"} and col["precision"]:
            annotations.extend([f'precision = {col["precision"]}', f'scale = {col["scale"] or 0}'])
        fields.append("    @Id\n" if col["pk"] else "")
        fields.append("    @Column(" + ", ".join(annotations) + ")\n")
        if col["pk"] and col["generated"]:
            fields.append("    @GeneratedValue(strategy = GenerationType.IDENTITY)\n")
        fields.append(f'    private {col["type"]} {col["java"]};\n\n')
        cap = col["java"][:1].upper() + col["java"][1:]
        getters.append(f'    public {col["type"]} get{cap}() {{ return {col["java"]}; }}\n')
        getters.append(f'    public void set{cap}({col["type"]} value) {{ this.{col["java"]} = value; }}\n')

    (base / f"{entity}.java").write_text(
        f'''package {package};

import jakarta.persistence.*;

@Entity
@Table(name = "{table}")
public class {entity} {{
{''.join(fields)}{''.join(getters)}}}
''', encoding="utf-8")
    (base / f"{entity}Repository.java").write_text(
        f'''package {package};

import org.springframework.data.jpa.repository.JpaRepository;

public interface {entity}Repository extends JpaRepository<{entity}, {key['type']}> {{
}}
''', encoding="utf-8")
    (base / f"{entity}Controller.java").write_text(
        f'''package {package};

import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

@Controller
@RequestMapping("/{route}")
public class {entity}Controller {{
    private final {entity}Repository repository;

    public {entity}Controller({entity}Repository repository) {{ this.repository = repository; }}

    @GetMapping
    public String list(Model model) {{
        model.addAttribute("items", repository.findAll());
        return "{route}/list";
    }}

    @GetMapping("/new")
    public String createForm(Model model) {{
        model.addAttribute("item", new {entity}());
        return "{route}/form";
    }}

    @PostMapping
    public String save(@ModelAttribute("item") {entity} item) {{
        repository.save(item);
        return "redirect:/{route}";
    }}

    @GetMapping("/{{id}}/edit")
    public String editForm(@PathVariable("id") {key['type']} id, Model model) {{
        model.addAttribute("item", repository.findById(id).orElseThrow());
        return "{route}/form";
    }}

    @PostMapping("/{{id}}/delete")
    public String delete(@PathVariable("id") {key['type']} id) {{
        repository.deleteById(id);
        return "redirect:/{route}";
    }}
}}
''', encoding="utf-8")

    headers = "".join(f'        <th>{col["sql"]}</th>\n' for col in columns)
    cells = "".join(f'        <td th:text="*{{item.{col["java"]}}}"></td>\n' for col in columns)
    (templates / "list.html").write_text(
        f'''<!doctype html>
<html lang="de" xmlns:th="http://www.thymeleaf.org">
<head><meta charset="utf-8"><title>{entity}</title></head>
<body>
<h1>{entity}</h1>
<p><a th:href="@{{/{route}/new}}">Neu anlegen</a></p>
<table>
    <thead><tr>
{headers}        <th>Aktionen</th>
    </tr></thead>
    <tbody>
    <tr th:each="item : ${{items}}">
{cells}        <td>
            <a th:href="@{{/{route}/{{id}}/edit(id=${{item.{key['java']}}})}}">Bearbeiten</a>
            <form th:action="@{{/{route}/{{id}}/delete(id=${{item.{key['java']}}})}}" method="post">
                <button type="submit">Löschen</button>
            </form>
        </td>
    </tr>
    </tbody>
</table>
</body>
</html>
''', encoding="utf-8")

    form_fields = []
    for col in columns:
        if col["pk"] and col["generated"]:
            form_fields.append(f'    <input type="hidden" th:field="*{{{col["java"]}}}">')
            continue
        input_type = "number" if col["type"] in {"Integer", "Long", "Short", "Byte", "Double", "Float", "java.math.BigDecimal"} else "text"
        required = " required" if col["pk"] or not col["nullable"] else ""
        form_fields.append(
            f'    <p><label>{col["sql"]}: <input type="{input_type}" th:field="*{{{col["java"]}}}"{required}></label></p>'
        )
    (templates / "form.html").write_text(
        f'''<!doctype html>
<html lang="de" xmlns:th="http://www.thymeleaf.org">
<head><meta charset="utf-8"><title>{entity} bearbeiten</title></head>
<body>
<h1>{entity} bearbeiten</h1>
<form th:action="@{{/{route}}}" th:object="${{item}}" method="post">
{chr(10).join(form_fields)}
    <button type="submit">Speichern</button>
</form>
<p><a th:href="@{{/{route}}}">Zurück</a></p>
</body>
</html>
''', encoding="utf-8")

    (resources / "schema.sql").write_text(schema_file.read_text(encoding="utf-8"), encoding="utf-8")
    (resources / "application.properties").write_text(
        "spring.jpa.hibernate.ddl-auto=none\n"
        "spring.sql.init.mode=always\n"
        "spring.datasource.url=jdbc:h2:mem:appdb;DB_CLOSE_DELAY=-1\n"
        "spring.datasource.username=sa\n"
        "spring.datasource.password=\n", encoding="utf-8")
    print(f"Generiert: {entity} Entity, Repository, Controller und Thymeleaf-CRUD unter /{route}")


def main():
    if len(sys.argv) != 4:
        print("Aufruf: python3 generate-crud.py schema.sql projektordner paket.name", file=sys.stderr)
        return 2
    schema_file, project, package = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    if not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", package):
        print("Ungültiger Java-Paketname.", file=sys.stderr)
        return 2
    try:
        generate(schema_file, project, package)
    except (OSError, ValueError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
