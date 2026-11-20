#!/usr/bin/env bash
set -euo pipefail

# Minimaler Wrapper um Spring Initializr. Der Projektname wird zugleich
# als artifactId, name und Basisverzeichnis verwendet.
project_name="${1:-demo}"

if [[ ! "$project_name" =~ ^[a-zA-Z0-9._-]+$ ]]; then
  echo "Ungültiger Projektname: nur Buchstaben, Ziffern, Punkt, Unterstrich und Bindestrich sind erlaubt." >&2
  exit 2
fi

output_file="${project_name}.zip"

echo "Erzeuge ${output_file} über Spring Initializr …"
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
  --data-urlencode 'dependencies=web' \
  --output "$output_file"

echo "Fertig: ${output_file}"
