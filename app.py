from flask import Flask, request, jsonify, render_template
import paramiko
import time

app = Flask(__name__)

# Mapeamento das OLTs
OLTS = {
    "gloria": "172.16.1.18",
    "mirim": "172.16.1.10",
    "cpd": "172.16.1.30",
    "samambaia": "172.16.1.14",
    "boqueirao": "172.16.1.26"
}

OLT_USER = "suporte"
OLT_PASS = "*j3SUs170184"

def formatar_saida(linhas):
    colunas_divididas = [linha.split() for linha in linhas if linha.strip()]
    
    if not colunas_divididas:
        return []

    max_colunas = max(len(linha) for linha in colunas_divididas)

    for linha in colunas_divididas:
        while len(linha) < max_colunas:
            linha.append('')

    colunas_transpostas = list(zip(*colunas_divididas))
    tamanhos_colunas = [max(len(str(item)) for item in col) for col in colunas_transpostas]

    linhas_formatadas = []
    for linha in colunas_divididas:
        linha_formatada = '  '.join(str(valor).ljust(tamanhos_colunas[i]) for i, valor in enumerate(linha))
        linhas_formatadas.append(linha_formatada)

    return linhas_formatadas

def executar_comando_olt(ip, gpon_port):
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(ip, username=OLT_USER, password=OLT_PASS)

        shell = ssh.invoke_shell()
        time.sleep(1)
        shell.recv(1000)

        def enviar(shell, cmd, tempo=1):
            shell.send(cmd + '\n')
            time.sleep(tempo)
            output = ""
            while True:
                if shell.recv_ready():
                    parte = shell.recv(65535).decode(errors="ignore")
                    output += parte
                    if "{ <cr>" in parte:
                        shell.send('\n')
                        time.sleep(0.5)
                    if "---- More" in parte:
                        shell.send(' ')
                        time.sleep(0.5)
                    time.sleep(1)
                    if not shell.recv_ready():
                        break
                else:
                    time.sleep(0.5)
            return output

        enviar(shell, 'enable')
        output = enviar(shell, f'display ont info summary {gpon_port}', tempo=2)
        linhas = output.splitlines()

        linhas_limpa = [linha for linha in linhas if not ("Press" in linha and "break" in linha)]

        # 1. Identificar as ONUs offline
        offline_lines = [linha for linha in linhas_limpa if '-/-' in linha.lower()]
        offline_ids = [linha.split()[0] for linha in offline_lines if linha.strip()]

        # 2. Buscar linhas completas correspondentes aos mesmos IDs (mesmo se login estiver diferente de -/-)
        login_lines_por_id = []
        for oid in offline_ids:
            linha_match = next((linha for linha in linhas_limpa if linha.strip().startswith(oid)), None)
            if linha_match:
                login_lines_por_id.append(linha_match)

        ssh.close()

        resultado_formatado = ''

        if offline_lines:
            offline_formatado = formatar_saida(offline_lines)
            resultado_formatado += '<span class="titulo-secao">ONU´s Offline:</span>\n\n'
            resultado_formatado += '\n'.join(offline_formatado) + '\n\n'

        if login_lines_por_id:
            resultado_formatado += '-' * 80 + '\n\n'
            resultado_formatado += '<span class="titulo-secao">Login´s Off</span>\n\n'
            login_formatado = formatar_saida(login_lines_por_id)
            resultado_formatado += '\n'.join(login_formatado) + '\n\n'

        if not resultado_formatado.strip():
            resultado_formatado = "Nessa GPON Não há ONU´S offlines"

        return resultado_formatado.strip()

    except Exception as e:
        return f"Erro: {str(e)}"


@app.route('/')
def pagina_inicial():
    return render_template('index.html')

@app.route('/verificar', methods=['POST'])
def verificar():
    dados = request.get_json()
    olt_nome = dados.get('olt')
    porta = dados.get('porta')

    ip = OLTS.get(olt_nome)
    if not ip:
        return "OLT inválida ou não encontrada.", 400

    resultado = executar_comando_olt(ip, porta)
    return resultado

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=4000)


