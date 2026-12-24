# ESP Hub

Catálogo de projetos para ESP32 que o visitante **instala direto pelo navegador** (Chrome ou Edge): conecta a placa por USB, clica em *Instalar* e pronto. Sem Arduino IDE.

O site é estático, gerado por [`scripts/hub.py`](scripts/hub.py) a partir da pasta [`projects/`](projects) e publicado no GitHub Pages. A gravação usa o [ESP Web Tools](https://esphome.github.io/esp-web-tools/) (Web Serial) e, nos projetos com Wi-Fi, o protocolo [Improv](https://www.improv-wifi.com/) para configurar a rede pelo cabo.

## Projetos

| Projeto | Placa | Descrição |
|---|---|---|
| [ESP Music Server](projects/esp-music-server) | ESP32-S3 | Servidor de música com cartão SD pela rede Wi-Fi |

## Estrutura

```
esp-hub/
├── projects/
│   └── <id-do-projeto>/
│       ├── project.json          # nome, descrição, placa, bibliotecas, ligações...
│       └── firmware/<sketch>/<sketch>.ino
├── site/                         # estilo e script da página (style.css, app.js)
├── site.json                     # título e link do repositório
├── scripts/hub.py                # validate | plan | build
├── docs/ADICIONAR_PROJETO.md     # passo a passo para um novo projeto
└── .github/workflows/build.yml   # valida, compila cada projeto e publica o site
```

## Como funciona o CI

1. **Validar**: `hub.py validate` confere todos os `project.json`.
2. **Compilar**: uma tarefa por projeto e variante (`arduino-cli`). Cada projeto de ESP32-S3 sai em duas variantes, uma com a Serial na USB nativa e outra na ponte UART (CH340/CP210x). O manifesto aponta a certa conforme a porta usada.
3. **Gerar o site**: `hub.py build` monta `dist/` (catálogo, uma página por projeto, `manifest.json` e binários).
4. **Publicar**: em push na `main`, o GitHub Pages recebe o `dist/`. Em pull requests só valida e compila.

## Publicar (uma vez)

1. Crie o repositório **público** no GitHub (o Pages gratuito exige isso; o repositório não tem segredos).
2. Em `site.json` e nos `links` dos projetos, troque `SEU_USUARIO` pelo seu usuário. Em `LICENSE`, troque `SEU NOME`.
3. `git push` na `main`.
4. No GitHub: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
5. Rode o fluxo (*Actions → Build e publicar o site → Run workflow*). O endereço sai no fim do job de publicação: `https://SEU_USUARIO.github.io/NOME_DO_REPOSITORIO/`.

Os links do site são relativos, então ele funciona tanto em `usuario.github.io/repo/` quanto num domínio próprio (**Settings → Pages → Custom domain**).

## Publicar o app (Android, Linux, Windows) de um projeto

Os instaladores ficam numa *release* fixa do GitHub (uma por projeto, com tag `<id>-app`), e a página do projeto aponta para ela em `downloads` do `project.json`. Os nomes dos arquivos são fixos, então os links nunca mudam quando você atualiza o app.

```bash
cd PASTA_ONDE_ESTAO_OS_ARQUIVOS   # espmusic-android.apk, espmusic-linux-amd64.deb, espmusic-windows-x64.zip

# primeira vez
gh release create esp-music-server-app -R MichelpereiraDev/esp-hub \
  --title "ESP Music Server: app" --notes "Instaladores do app." \
  espmusic-android.apk espmusic-linux-amd64.deb espmusic-windows-x64.zip

# nas próximas versões (substitui os arquivos de mesmo nome)
gh release upload esp-music-server-app -R MichelpereiraDev/esp-hub --clobber \
  espmusic-android.apk espmusic-linux-amd64.deb espmusic-windows-x64.zip
```

Se mudar os nomes dos arquivos, ajuste as `url` em `projects/<id>/project.json`. Para arquivos pequenos dá para usar `"file"` em vez de `"url"`, mas isso engorda o histórico do git a cada versão.

## Testar no seu computador

```bash
python3 scripts/hub.py validate
python3 scripts/hub.py build --firmware-dir fw --out dist --allow-missing   # binários vazios, só para ver o visual
python3 -m http.server -d dist 8000                                          # abra http://localhost:8000
```

Para gravar de verdade pelo `localhost`, use os binários compilados: baixe o artefato **site** de um run do CI (aba *Actions*) e rode o `http.server` dentro dele. O `localhost` conta como endereço seguro para a Web Serial.

## Segurança

O site grava na placa o firmware que está no catálogo. Por isso só quem tem permissão de escrita no repositório adiciona projetos (por pull request revisado). Não publique firmware com senhas ou chaves.

## Licença

MIT. Veja [`LICENSE`](LICENSE).
