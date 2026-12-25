# Pacote Windows de teste

Este pacote é uma versão portátil para validação, não um instalador. Não instala serviços, não cria contas e não liga a serviços cloud. Os dados permanecem no computador.

## Construção reproduzível

Requisitos: Windows 10/11 de 64 bits, Python 3.11 ou 3.12 e acesso à Internet para instalar dependências.

Na raiz do repositório, executar:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[ui,package]"
pyinstaller --clean --noconfirm packaging/SwapMasterAI.spec
```

O resultado é a pasta `dist\SwapMasterAI\`, com `SwapMasterAI.exe` e as bibliotecas necessárias. Copiar a pasta inteira; não separar o executável dos ficheiros que o acompanham.

A CI constrói esta pasta em `windows-latest`, executa `SwapMasterAI.exe --smoke` e guarda a pasta como artefacto do workflow/PR. O smoke test usa Qt em modo offscreen, constrói a janela, confirma o aviso de segurança e fecha sem abrir a interface normal.

## Primeira execução no Windows

1. Descarregar o artefacto do workflow da PR e extrair o ZIP para uma pasta do utilizador, por exemplo `Documentos\SwapMasterAI`.
2. Manter todos os ficheiros da pasta `SwapMasterAI` juntos.
3. Executar `SwapMasterAI.exe`.
4. Se o Windows SmartScreen apresentar um aviso, confirmar que o ficheiro veio do artefacto esperado e só então decidir se pretende continuar. O executável não está assinado; não prometemos ausência de avisos.
5. O programa não necessita de privilégios de administrador para guardar os dados.

Não existe instalador MSI, integração com a Microsoft Store nem assinatura de código nesta fase. A instalação no computador do André é uma decisão dele e não faz parte dos testes automáticos.

## Base de dados e privacidade

No Windows, a base SQLite fica em:

`%LOCALAPPDATA%\SwapMaster AI\swapmaster.sqlite3`

Se `LOCALAPPDATA` não estiver definido, o programa usa `%USERPROFILE%\AppData\Local\SwapMaster AI\swapmaster.sqlite3`. Esta localização pertence ao perfil do utilizador, não à pasta do executável, e evita depender de permissões de administrador. O programa cria a pasta automaticamente.

Não há contas, sincronização cloud ou envio automático dos projetos. A opção `--database` permite indicar explicitamente outro caminho local.

## Cópia de segurança

1. Fechar completamente o SwapMaster AI.
2. Abrir o Explorador de Ficheiros e escrever `%LOCALAPPDATA%\SwapMaster AI` na barra de endereço.
3. Copiar `swapmaster.sqlite3` para uma unidade ou pasta de backup diferente.
4. Guardar a cópia com uma data no nome. Não guardar a única cópia no mesmo disco do programa.

Fazer a cópia com a aplicação fechada evita copiar apenas o ficheiro principal enquanto SQLite ainda pode ter dados em ficheiros auxiliares WAL.

## Diagnóstico de arranque

O executável é windowed, sem consola persistente. Se o arranque falhar, o programa tenta escrever a exceção e o traceback em:

`%LOCALAPPDATA%\SwapMaster AI\logs\startup.log`

Se essa pasta não puder ser escrita, tenta:

`%TEMP%\SwapMasterAI\logs\startup.log`

Também tenta apresentar uma mensagem de erro. A opção `--version` imprime a versão e termina; `--smoke` verifica Qt, janela e base temporária sem abrir a interface normal.

## Avisos de engenharia

A janela mantém permanentemente o aviso:

**AVALIAÇÃO PRELIMINAR — não prova que a troca é segura, legal ou pronta a fabricar. NOT FOR MANUFACTURE até revisão independente por profissional qualificado.**

O projeto «EXEMPLO INVENTADO — não é um carro real» e todos os seus valores são fictícios e servem apenas para demonstração. Não usar como referência técnica, prova de compatibilidade ou base de fabrico.
