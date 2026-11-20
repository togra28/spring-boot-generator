#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
project_name="${1:-demo}"
schema_file="${2:-${script_dir}/schema.sql}"

if [[ ! "$project_name" =~ ^[a-zA-Z0-9._-]+$ ]]; then
  echo "Ungültiger Projektname: nur Buchstaben, Ziffern, Punkt, Unterstrich und Bindestrich sind erlaubt." >&2
  exit 2
fi
if [[ ! -f "$schema_file" ]]; then
  echo "Schema-Datei nicht gefunden: $schema_file" >&2
  exit 2
fi
if [[ -e "$project_name" ]]; then
  echo "Zielordner existiert bereits: $project_name" >&2
  exit 2
fi

output_file="${project_name}.zip"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

echo "Erzeuge Spring-Boot-Projekt über Spring Initializr …"
curl --fail --location --silent --show-error --get \
  'https://start.spring.io/starter.zip' \
  --data-urlencode 'type=maven-project' \
  --data-urlencode 'language=java' \
  --data-urlencode 'groupId=de.example' \
  --data-urlencode "artifactId=${project_name}" \
  --data-urlencode "name=${project_name}" \
  --data-urlencode "baseDir=${project_name}" \
  --data-urlencode 'packageName=de.example' \
  --data-urlencode 'packaging=jar' \
  --data-urlencode 'dependencies=web,data-jpa,thymeleaf,h2' \
  --output "$output_file"

unzip -q "$output_file" -d "$tmp_dir"
if [[ ! -d "$tmp_dir/$project_name" ]]; then
  echo "Unerwarteter Inhalt im Spring-Initializr-ZIP." >&2
  exit 1
fi
mv "$tmp_dir/$project_name" "$project_name"
python3 "$script_dir/generate-crud.py" "$schema_file" "$project_name" de.example

echo "Fertig: Projekt in ./$project_name (ZIP: $output_file)"
echo "Starten mit: cd $project_name && ./mvnw spring-boot:run"
