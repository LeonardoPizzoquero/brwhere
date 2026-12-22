# brwhere

[![ci](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml)

**Lê endereços brasileiros do jeito que as pessoas escrevem e confere se eles existem. Roda no seu
computador: sem chave de API, e nenhum endereço sai da máquina.**

[English](README.md)

```
$ brwhere find "av fernandes lima 1500, farol, maceio"
AVENIDA FERNANDES LIMA, FAROL, Maceió - AL, 57050-000
  -9.64040, -35.73519
  confidence: high
  check: number 1500 is not in the register
```

Um modelo de linguagem separa bem as partes de um endereço, mas não tem como saber se a rua existe e pode
inventar um CEP. O brwhere compara o endereço com o
[cadastro do Censo 2022](https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/)
(CNEFE, do IBGE), que tem mais de 100 milhões de endereços com coordenadas. Ele responde com o que está no
cadastro, quanta certeza tem e o que conferir.

## Resultados

Medidos **uma única vez**, com o código congelado, em dois estados que não foram usados para escolher as regras.
Os endereços são reais: locais de votação das eleições de 2024, digitados pelos cartórios eleitorais e publicados
pelo [TSE](https://dadosabertos.tse.jus.br/). A rua está certa quando tem um endereço a até 300 metros do local de votação.

| | Paraíba | Espírito Santo |
|---|---|---|
| Endereços | 1.411 | 1.595 |
| **Rua certa em primeiro** | **86,0%** | **70,1%** |
| Rua certa entre as 5 primeiras | 92,0% | 75,3% |
| Mesmo CEP do TSE | 77,5% | 60,3% |

| Confiança, nos dois estados | Respostas | Acertos |
|---|---|---|
| high (alta) | 60% | **94,4%** |
| medium (média) | 22% | 72,4% |
| low (baixa) | 18% | 26,8% |

**Por que o Espírito Santo foi tão pior:** um em cada cinco endereços de lá é "Rua Principal" ou "Rua Projetada",
nomes que se repetem em todo povoado, e só 68% dos locais têm no cadastro uma rua com o nome escrito a até
300 metros (na Paraíba, 79%). Espere o mesmo em áreas rurais de outros estados.

**Contra um modelo de linguagem.** Em 300 endereços de outros dois estados, a primeira versão do brwhere e o
Claude Opus 5.6, lendo o mesmo texto e usando a mesma busca, empataram: 86,0% e 86,3%. Quando o Opus teve
que dar o CEP sozinho, sem cadastro, acertou 16% nas cidades em que cada rua tem o seu CEP, e o brwhere, 44%.
O CEP certo só está no cadastro do Censo em 69% desses casos, então esse é o teto.

O que saber sobre esses números:

- **São endereços oficiais, não mensagens de chat.** Eles têm abreviações, erros de digitação e números faltando,
  mas as pessoas escrevem pior que isso numa conversa. Isso não foi medido.
- **As coordenadas não são perfeitas.** Entre os erros que lemos, algumas ruas eram as certas, com o local de votação a
  pouco mais de 300 metros.
- Vale usar o nível de confiança: veja quanto cada um acerta.

Para repetir: `python benchmarks/tse.py --install PB ES` e `python benchmarks/tse.py PB ES`.

## Instalação

```bash
pip install "brwhere[mcp] @ git+https://github.com/LeonardoPizzoquero/brwhere"
brwhere install "Campinas - SP"      # uma cidade, uns 20 segundos
brwhere install SE                   # ou um estado inteiro
```

O cadastro é baixado do IBGE uma única vez, cidade por cidade, e fica em `~/.brwhere` (ou em `BRWHERE_DATA`).
Quatro estados pequenos, com 6 milhões de endereços, ocupam 54 MB. Cidades grandes levam minutos.

## Linha de comando

```bash
brwhere find "r. sacramento 25 ap 12, centro, campinas"       # -k 5 mostra outras opções; --json, para programas
brwhere read "r. das flores 25 ap 12, cambuí, campinas"        # só separa as partes; não precisa do cadastro
brwhere check clientes.csv -c endereco -c cidade               # todas as linhas de um CSV
```

O `check` copia o arquivo e acrescenta a rua oficial, o CEP, as coordenadas, a confiança e os avisos.

## Python

```python
from brwhere import Finder

finder = Finder()  # use sempre o mesmo: ele lembra das cidades que já leu
result = finder.find("av fernandes lima 1500, farol, maceio")
best = result.matches[0]
print(best.street, best.neighbourhood, best.cep, best.latitude, best.longitude)
print(result.confidence, result.warnings)
print(result.address.number)  # o que foi lido do texto
```

## Para agentes de IA (MCP)

```bash
claude mcp add brwhere -- brwhere mcp
```

| Ferramenta | O que faz |
|---|---|
| `find_address(address, city?, k?)` | rua oficial, bairro, CEP e coordenadas, com confiança e avisos |
| `read_address(address)` | só separa as partes do texto |
| `install_city(city)` | baixa o cadastro de uma cidade, uma única vez |

O modelo entende a conversa, e o brwhere confirma o endereço. Há também uma
[skill](skills/brwhere/SKILL.md) e um [`llms.txt`](llms.txt).

## Como funciona

1. **Leitura**: regras tiram do texto o CEP, a cidade e o estado, e depois a rua, o número, o complemento e o
   bairro. As abreviações são escritas por extenso ("Dep." vira "Deputado").
2. **Comparação**: o nome da rua é comparado com todas as ruas da cidade, sem ligar para acentos, ordem das palavras e
   pequenos erros. Números e letras soltas no nome pesam bastante, porque "Rua A 51" não é "Rua A 52".
3. **Escolha**: o bairro e o CEP decidem entre ruas com o mesmo nome.
4. **Dúvida**: a confiança cai quando o nome é só parecido, quando o bairro não bate ou quando outro lugar
   serve quase tão bem.

## Limites

- O cadastro é de **2022**. Faltam ruas mais novas, e os CEPs são os que os recenseadores tinham.
- O número da casa é informado, mas ainda não ajuda a escolher a rua.
- Endereços rurais ("sítio, km 12") muitas vezes não estão no cadastro de um jeito que dê para achar.
- Os nomes dos bairros são os do Censo, em maiúsculas e sem acentos.

## Desenvolvimento

Veja o [AGENTS.md](AGENTS.md). Licença MIT. O cadastro é do IBGE e não faz parte deste pacote.
