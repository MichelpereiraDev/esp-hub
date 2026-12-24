# Adicionar um projeto ao catálogo

1. Crie a pasta `projects/<id>/` (o `id` usa letras minúsculas, números e hífen, por exemplo `termometro-wifi`).
2. Coloque o sketch em `projects/<id>/firmware/<sketch>/<sketch>.ino`. O nome da pasta e do `.ino` precisam ser iguais (regra do Arduino).
3. Crie `projects/<id>/project.json`:

```json
{
  "id": "termometro-wifi",
  "name": "Termômetro Wi-Fi",
  "tagline": "Frase curta que aparece no cartão do catálogo.",
  "icon": "🌡️",
  "tags": ["sensor", "Wi-Fi"],
  "board": "esp32s3",
  "sketch": "firmware/termometro",
  "options": "PartitionScheme=huge_app",
  "libraries": ["DHT sensor library"],
  "wifi": true,
  "description": ["Primeiro parágrafo.", "Segundo parágrafo."],
  "requirements": ["ESP32-S3", "Sensor DHT22"],
  "sections": [{"title": "Ligações", "items": ["DATA → GPIO 4"]}],
  "after_install": ["Abra o endereço mostrado no Serial Monitor."],
  "links": [{"label": "Código-fonte", "url": "https://github.com/..."}]
}
```

4. Rode `python3 scripts/hub.py validate`. Ele aponta o que estiver errado.
5. Faça um pull request (ou push na `main`). O CI compila e publica.

## Campos

| Campo | Obrigatório | Descrição |
|---|---|---|
| `id` | sim | Igual ao nome da pasta |
| `name`, `tagline` | sim | Título e frase do cartão |
| `sketch` | sim | Pasta do sketch, relativa ao projeto |
| `board` | não | Hoje só `esp32s3` (padrão). Outros chips entram na tabela `BOARDS` de `scripts/hub.py` |
| `options` | não | Opções extras do FQBN do `arduino-cli`, separadas por vírgula (`PartitionScheme=huge_app`, `PSRAM=opi`...) |
| `libraries` | não | Nomes do Gerenciador de Bibliotecas do Arduino |
| `version` | não | Se faltar, vem de `#define FW_VERSION "x.y.z"` no sketch |
| `wifi` | não | `true` mostra no passo a passo a etapa de configurar o Wi-Fi (Improv). O sketch precisa implementar o Improv: veja o `esp-music-server` |
| `downloads` | não | Botões de download na página (apps, manuais...). Cada item: `label`, `platform` (`android`, `linux`, `windows`), `note` e **`url`** (link direto) ou **`file`** (arquivo dentro da pasta do projeto, copiado para o site). Para arquivos grandes use uma *release* (veja o README) |
| `description`, `requirements`, `sections`, `after_install`, `links`, `tags`, `icon` | não | Conteúdo da página |
| `variants` | não | Por padrão, duas variantes para o S3 (Serial na USB nativa e na ponte UART). Só mude se souber o motivo |

## Wi-Fi sem editar código (Improv)

Se o projeto precisa de Wi-Fi, não deixe a senha no código. Use a biblioteca **Improv WiFi Library**, como em [`projects/esp-music-server`](../projects/esp-music-server/firmware/espmusic_hw125/espmusic_hw125.ino): ela escuta a Serial, recebe a rede da página de instalação e o firmware salva em `Preferences`. Use `Serial` para o Improv, pois é por ela que a página fala com a placa.

## Atenção

- Projetos que usam a Serial para outra coisa (protocolos, dados binários) podem confundir o Improv. Nesses casos deixe `"wifi": false`.
- O CI nunca grava na placa: só compila. Teste cada versão em hardware antes de publicar.
