# spring-boot-generator

Ein schlanker Spring-Boot-Projektgenerator auf Basis von Spring Initializr (`start.spring.io`) und `curl`.

## Projekt erzeugen

Voraussetzungen: `bash` und `curl`.

```bash
bash ./create-project.sh mein-projekt
```

Das Skript ruft `https://start.spring.io/starter.zip` auf und speichert das erzeugte Maven-/Java-Projekt als `mein-projekt.zip`. Der Projektname wird als Artifact-ID, Anzeigename und Basisverzeichnis verwendet. Als Beispiel ist die Abhängigkeit `web` eingetragen; weitere Initializr-Parameter können im Skript ergänzt werden.

Ohne Argument wird ein Projekt namens `demo` erzeugt:

```bash
bash ./create-project.sh
```

Anschließend kann das ZIP entpackt und das Projekt gestartet werden:

```bash
unzip mein-projekt.zip
cd mein-projekt
./mvnw spring-boot:run
```
