# Contribuindo com o Revela

Valeu pelo interesse! Qualquer ajuda conta: reportar bug, sugerir ideia, melhorar texto ou mandar código.

## Rodando localmente

```bash
git clone https://github.com/DanielFA1/revela.git
cd revela
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/macOS

pip install -e ".[dev]"        # básico + ferramentas de teste
pip install -e ".[ia]"         # opcional: recursos de IA

python -m revela --dev         # recarrega sozinho ao salvar
```

## Antes de abrir o PR

```bash
ruff check .     # lint
pytest           # testes (os de IA são pulados se os modelos não estiverem instalados)
pytest -m ia     # só os testes de IA
```

## Onde fica cada coisa

| Caminho | O que é |
|---|---|
| `revela/__main__.py` | Linha de comando (`python -m revela`) |
| `revela/__init__.py` | `create_app()` — monta o Flask |
| `revela/config.py` | Configuração por variáveis de ambiente |
| `revela/web.py` | Rotas HTTP |
| `revela/pipeline.py` | Tudo que acontece com uma imagem: abrir → editar → IA → salvar |
| `revela/fila.py` | Fila em memória (threads), com progresso e cancelamento |
| `revela/progresso.py` | `reportar(etapa, fração)`: ponto de progresso e de cancelamento |
| `revela/i18n.py` | Mensagens do servidor em pt/en/es |
| `revela/ia/` | Um arquivo por recurso de IA + `modelos.py` (download/verificação/cache) e `dispositivo.py` (GPU/CPU) |
| `revela/templates/index.html` | Estrutura da página |
| `revela/static/js/app.js` | Toda a interface (JS puro, sem build) |
| `revela/static/js/i18n.js` | Textos da interface em pt/en/es |
| `packaging/` | Executável do Windows (PyInstaller) |
| `revela/static/css/app.css` | Estilos |
| `tests/` | Testes com pytest |

## Adicionando um idioma

1. Em `revela/static/js/i18n.js`, copie o bloco `en`, traduza e adicione a sigla em `IDIOMAS`.
2. Adicione a `<option>` no `<select id="lang">` de `revela/templates/index.html`.
3. Em `revela/i18n.py`, inclua a sigla em `IDIOMAS` e a tradução de cada mensagem.
4. `pytest` confere se nenhuma chave ficou faltando. Se quiser, traduza também o README (`README.xx.md`).

## Gerando o executável

```bash
pip install . pyinstaller
pyinstaller packaging/revela.spec            # dist/Revela.exe (versão leve)
```

A versão com IA e a publicação na Release são feitas pelo GitHub Actions ao enviar uma tag `v*`
(veja `.github/workflows/release.yml`).

## Regras da casa

- **Nada sai da máquina do usuário.** Sem analytics, sem CDN, sem fontes externas. Modelos de IA só
  podem ser baixados do repositório oficial e com SHA-256 conferido (veja `docs/MODELOS.md`).
- **IA é opcional.** O app tem que funcionar só com `pip install -e .`. Novos recursos de IA devem
  aparecer desativados (com a instrução de instalação) quando a biblioteca faltar.
- **Sem build no front.** HTML/CSS/JS puro, para qualquer pessoa conseguir mexer.
- Código em português, nomes curtos e claros. Texto novo na interface vai em `i18n.js` nos 3 idiomas.
- Recurso novo vem com teste.
- Etapas demoradas chamam `reportar()` de vez em quando: é o que permite mostrar progresso e cancelar.
