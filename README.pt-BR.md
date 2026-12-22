# brwhere

[![ci](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonardoPizzoquero/brwhere/actions/workflows/ci.yml)

**Lê endereços brasileiros do jeito que as pessoas escrevem e confere se eles existem. Roda no seu
computador: sem chave de API, e nenhum endereço sai da máquina.**

[English](README.md)

```
$ brwhere find "r. pe cicero 410, centro, juazeiro do norte"
RUA PADRE CICERO, CENTRO, Juazeiro do Norte - CE, 63010-020
  -7.20194, -39.31846
  confidence: high
  check: it could also be RUA PADRE CICERO, SALESIANOS, 63050208
  check: number 410 is not in the register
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

| | Ceará, 0.1 | Ceará, **0.2** | Paraná, 0.1 | Paraná, **0.2** |
|---|---|---|---|---|
| Endereços | 2.949 | 2.949 | 3.698 | 3.698 |
| **Rua certa em primeiro** | 84,6% | **87,4%** | 86,2% | **91,2%** |
| Rua certa entre as 5 primeiras | 90,9% | 92,5% | 92,1% | 94,4% |
| Mesmo CEP do TSE | 71,7% | 72,4% | 79,7% | 80,9% |

| Confiança, nos dois estados | Respostas, 0.1 | Acertos, 0.1 | Respostas, **0.2** | Acertos, **0.2** |
|---|---|---|---|---|
| high (alta) | 66% | 95,0% | 72% | **96,5%** |
| medium (média) | 24% | 78,9% | 14% | 84,6% |
| low (baixa) | 10% | 40,2% | 13% | 56,7% |

**Esta foi a segunda tentativa.** A primeira 0.2 não passou no teste, em Tocantins e Santa Catarina: era melhor no
total, mas pior em Tocantins, e a confiança "high" só acertou 90,8%. Ela não sabia que "Rua 03" é "Rua Três" nem que
"Setor" lá é um tipo de bairro. Isso foi corrigido, os dois estados viraram dados de desenvolvimento, e a
tabela acima vem de dois estados novos.

**Espere menos em áreas rurais.** O Espírito Santo é o estado mais difícil que medimos. Em 600 endereços de lá, usados no
desenvolvimento e com um critério mais duro (o nome também precisa ser parecido), a rua certa veio em primeiro em 65,3% dos
casos com a 0.1 e em 72,0% com a 0.2. Um em cada cinco é "Rua Principal" ou "Rua Projetada", nomes que se repetem em todo povoado.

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

Para repetir: `python benchmarks/tse.py --install CE PR` e `python benchmarks/tse.py CE PR`.

## Instalação

```bash
pip install "brwhere[mcp]"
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
3. **Escolha**: entre ruas de nome parecido, conta o número da casa (a rua tem esse número, ou outros perto
   dele?), o CEP e o bairro, pelo nome ou pelo lugar no mapa. Em "Rua Principal, Pedra Lisa", o povoado diz
   mais que a rua, e a resposta pode ser "Estrada Pedra Lisa".
4. **Dúvida**: o `score` é a parcela de chance que cai naquele lugar, entre tudo o que é parecido. A confiança usa
   essa parcela, a semelhança dos nomes e se o bairro, o CEP ou o número confirmam.

As regras do passo 3 saíram de 48 gerações do [evolab](https://github.com/LeonardoPizzoquero/evolab) no problema
[`address-choice`](evolab/address-choice/README.md). O programa vencedor tinha 38 KB; as cinco regras que faziam a
maior parte do trabalho foram reescritas aqui.

## Limites

- O cadastro é de **2022**. Faltam ruas mais novas, e os CEPs são os que os recenseadores tinham.
- Endereços rurais ("sítio, km 12") muitas vezes não estão no cadastro de um jeito que dê para achar.
- Os nomes dos bairros são os do Censo, em maiúsculas e sem acentos.

## Desenvolvimento

Veja o [AGENTS.md](AGENTS.md). Licença MIT. O cadastro é do IBGE e não faz parte deste pacote.
