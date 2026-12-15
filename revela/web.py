"""Rotas HTTP."""
import io
import os
import zipfile

from flask import Blueprint, Response, current_app, jsonify, render_template, request, send_file, send_from_directory
from PIL import Image, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from . import __version__, ia, pipeline
from .fila import fila
from .i18n import Erro, idioma_da_requisicao, t

bp = Blueprint('web', __name__)

CABECALHOS_INFO = ('antes', 'depois', 'metodo', 'rostos', 'qualidade', 'reduzida', 'quadros', 'animacao')


@bp.route('/')
def index():
    return render_template('index.html', status=ia.status(), versao=__version__)


@bp.route('/status')
def status():
    return jsonify(versao=__version__, ia=ia.status(), heif=pipeline.TEM_HEIF, fila=fila.resumo())


# --- PWA: o service worker precisa ser servido da raiz para controlar o site todo
@bp.route('/sw.js')
def service_worker():
    resp = send_from_directory(current_app.static_folder, 'sw.js', mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@bp.route('/manifest.webmanifest')
def manifest():
    return send_from_directory(current_app.static_folder, 'manifest.webmanifest', mimetype='application/manifest+json')


# --- erros viram JSON com mensagem legível (no idioma da interface)
def _erro(chave, status):
    return jsonify(erro=t(chave, idioma_da_requisicao(request)), codigo=chave), status


@bp.app_errorhandler(Erro)
def erro_traduzivel(e):
    return jsonify(erro=e.traduzir(idioma_da_requisicao(request)), codigo=e.chave), e.status


@bp.app_errorhandler(ValueError)
def erro_valor(e):
    return jsonify(erro=str(e)), 400


@bp.app_errorhandler(UnidentifiedImageError)
def erro_imagem(e):
    return _erro('nao_e_imagem', 400)


@bp.app_errorhandler(Image.DecompressionBombError)
def erro_bomba(e):
    return _erro('bomba', 400)


@bp.app_errorhandler(RequestEntityTooLarge)
def erro_grande(e):
    return _erro('envio_grande', 413)


@bp.app_errorhandler(RuntimeError)
def erro_runtime(e):
    current_app.logger.exception('Erro inesperado')
    return _erro('erro_interno', 500)


# ---------------------------------------------------------------- utilidades

def _nome(nomes, i, arquivo):
    if i < len(nomes) and nomes[i].strip():
        # nunca deixa o usuário escapar de pasta via nome do arquivo
        return os.path.basename(nomes[i].strip().replace('\\', '/')) or f'imagem_{i + 1}'
    return os.path.splitext(os.path.basename(arquivo.filename or ''))[0] or f'imagem_{i + 1}'


def _opcoes():
    """Opções do formulário, com o logo da marca d'água (se houver) já validado."""
    o = pipeline.Opcoes.do_form(request.form)
    logo = request.files.get('marca_logo')
    return o.com_logo(logo.read() if logo else None)


def _arquivos():
    arquivos = request.files.getlist('imagens') or request.files.getlist('imagem')
    if not arquivos:
        raise Erro('sem_imagem')
    return arquivos


def _resposta_arquivo(dados, fmt, filename, info):
    resp = send_file(io.BytesIO(dados), mimetype=pipeline.MIMES[fmt], as_attachment=True, download_name=filename)
    for k in CABECALHOS_INFO:
        if k in info:
            resp.headers['X-' + k.capitalize()] = str(info[k])
    return resp


@bp.route('/miniatura', methods=['POST'])
def miniatura():
    arq = request.files.get('imagem')
    if not arq:
        raise Erro('sem_imagem')
    dados, dims = pipeline.miniatura(arq)
    resp = Response(dados, mimetype='image/jpeg')
    resp.headers['X-Dimensoes'] = dims
    return resp


# ---------------------------------------------------------------- processamento direto (API)

@bp.route('/processar', methods=['POST'])
@bp.route('/converter', methods=['POST'])  # nome antigo, mantido por compatibilidade
def processar():
    """Processa tudo e devolve na mesma resposta (1 arquivo, .zip ou .pdf)."""
    arquivos = _arquivos()
    o = _opcoes()
    nomes = request.form.getlist('nomes')
    cortes = request.form.getlist('cortes')

    def opcoes(i):
        return o.com_corte(cortes[i]) if i < len(cortes) else o

    # PDF: junta tudo em um arquivo só
    if o.formato == 'PDF':
        paginas = []
        for i, arq in enumerate(arquivos):
            img, _ = pipeline.abrir(arq)
            paginas.append(pipeline.processar(img, opcoes(i), {}))
        nome = _nome(nomes, 0, arquivos[0]) if len(arquivos) == 1 else 'imagens'
        return send_file(io.BytesIO(pipeline.gerar_pdf(paginas)), mimetype='application/pdf',
                         as_attachment=True, download_name=nome + '.pdf')

    resultados = []
    for i, arq in enumerate(arquivos):
        dados, fmt, info = pipeline.executar(arq, opcoes(i))
        resultados.append((f'{_nome(nomes, i, arq)}.{pipeline.EXTENSOES[fmt]}', dados, fmt, info))

    if len(resultados) == 1:
        filename, dados, fmt, info = resultados[0]
        return _resposta_arquivo(dados, fmt, filename, info)

    buf = io.BytesIO()
    usados = set()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for filename, dados, _, _ in resultados:
            base, ext = os.path.splitext(filename)
            n = 2
            while filename in usados:
                filename = f'{base}_{n}{ext}'
                n += 1
            usados.add(filename)
            zf.writestr(filename, dados)
    buf.seek(0)
    return send_file(buf, mimetype='application/zip', as_attachment=True,
                     download_name='imagens_processadas.zip')


# ---------------------------------------------------------------- fila (usada pela interface)

def _json_tarefa(tf):
    d = {'id': tf.id, 'status': tf.status, 'posicao': fila.posicao(tf),
         'etapa': tf.etapa, 'progresso': round(tf.progresso, 3)}
    if tf.erro:
        d['erro'] = tf.erro.traduzir(idioma_da_requisicao(request))
        d['codigo'] = tf.erro.chave
    if tf.status == 'pronto':
        d['arquivo'] = tf.filename
        d['tamanho'] = len(tf.resultado)
        d['info'] = {k: str(v) for k, v in tf.info.items() if k in CABECALHOS_INFO}
    return d


@bp.route('/tarefas', methods=['POST'])
def criar_tarefa():
    """Uma imagem por tarefa. Responde na hora (202); o processamento acontece na fila."""
    arq = _arquivos()[0]
    o = _opcoes()
    if o.formato == 'PDF':
        raise Erro('formato_invalido', formato='PDF')  # PDF junta várias imagens: use /processar
    nome = _nome(request.form.getlist('nomes') or [request.form.get('nome', '')], 0, arq)
    tf = fila.adicionar(arq.read(), nome, o)
    return jsonify(_json_tarefa(tf)), 202


@bp.route('/tarefas/<tid>')
def ver_tarefa(tid):
    return jsonify(_json_tarefa(fila.obter(tid)))


@bp.route('/tarefas/<tid>/resultado')
def baixar_tarefa(tid):
    tf = fila.retirar(tid)
    return _resposta_arquivo(tf.resultado, tf.formato, tf.filename, tf.info)


@bp.route('/tarefas/<tid>', methods=['DELETE'])
def cancelar_tarefa(tid):
    return jsonify(_json_tarefa(fila.cancelar(tid)))
