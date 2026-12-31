# ADR 0015 — Gatilho de custo do detector de PII, por padrão e por total

* **Status:** Aceito em 23/12/2026
* **Data:** 23/12/2026
* **Decisões relacionadas:** ADR 0004 — Detecção de PII em dois estágios; ADR 0009 — Convenção de medição; ADR 0012 — Cobertura de PII e o critério de admissão de tipos; ADR 0014 — Critério de aprovação da taxa de falso positivo de PII

## Contexto

O ADR 0004 registra um gatilho de reavaliação para o custo de varredura do detector de PII: a varredura sem candidatos ultrapassar **30 ns/char**. O ADR 0004 também registra, na seção de consequências, que **cada novo tipo de PII acrescenta uma varredura sobre o texto** (`0004:59`). As duas afirmações estão no mesmo documento e nunca foram multiplicadas: o modelo de custo do `0004:74` chama os 14 ns/char de **fixo** e não possui termo algum para a quantidade de padrões.

A palavra "fixo" é verdadeira em um detector de um padrão e falsa assim que a consequência da linha acima se realiza. O defeito, portanto, é anterior a qualquer medição e visível sem ela.

### A entrada do segundo padrão tornou o defeito acionável

Com a entrada do detector de e-mail, a varredura sem candidatos passou a ser medida com dois padrões. Duas execuções de rascunho do benchmark do ADR 0004, no mesmo código e no mesmo tamanho de 10.000 caracteres, registraram **23,08 e 25,52 ns/char no P50**, contra os **13,96 ns/char** do artefato com um padrão só.

A conta que decide não é extrapolação, e por isso não depende de uma reta que uma tabela de amostras não autoriza (`0009:21`):

* margem restante acima do estado atual: `30 − 23,08 = 6,92 ns/char`, ou `30 − 25,52 = 4,48 ns/char`;
* custo do padrão que acabou de entrar: `23,08 − 13,96 = 9,12 ns/char`.

**Sobra menos do que custou o último padrão, nas duas leituras.** A menos que o próximo padrão seja mais barato que o do e-mail, o gatilho dispara no terceiro padrão, qualquer que seja ele. O ADR 0012 decidiu cobertura para cinco tipos, e o telefone sozinho tem cinco padrões (`0012:141`, `0012:149`): o primeiro deles a entrar estoura o limite.

### Uma dispersão sem linha de base no registro

As duas observações de 23,08 e 25,52 diferem em **10,6%**, no mesmo código, no mesmo tamanho e com o mesmo `N`. O registro não contém par de observações nessas condições para servir de linha de base: as duas leituras de 10.000 caracteres existentes — 13,96 em `dia_04_pii_N_10_000.txt` e 14,36 em `dia_04_pii_N_100.txt` — diferem no `N`, e o próprio `0004:78` registra que `N` insuficiente desestabiliza os percentis.

Isso não altera a conclusão da subtração, que vale nas duas leituras, e é registrado para que a próxima execução não pareça contradizer este documento por ruído.

## Decisão

**O gatilho de custo de varredura do detector de PII passa a ter dois termos — um por padrão de reconhecimento e um total — e o gatilho de 30 ns/char do ADR 0004 fica satisfeito e aposentado, sem ser corrigido.**

### Por que o gatilho velho é aposentado e não corrigido

O limite de 30 ns/char nunca foi excedido por aquilo que media. Ele era verdade sobre um detector de um padrão, e o que muda não é a correção do número: é o **sujeito** dele. Gatilho cujo sujeito muda é gatilho novo, e não herda a justificativa do anterior.

Dizer que o limite "sempre foi por padrão" seria falso sobre o `0004:74`, que não tem termo para padrões. Por isso este registro não reinterpreta o limite velho — declara um limite novo, em documento próprio, e deixa o velho no lugar com o estado nomeado.

**O precedente é o `0014:208`**, sobre o gatilho 1 do próprio ADR 0004: *"Aquele gatilho permanece como está, inalterado e inacionável na sua própria redação; o número que ele manda comparar passa a existir aqui."* A mesma forma se aplica.

### Quatro coordenadas, e não três

O `4e26c73` fixou no ADR 0004 que o tamanho e o caminho fazem parte do gatilho, porque ler o mesmo limite contra outra medição altera a margem sem alterar o custo. Este registro acrescenta duas coordenadas pela mesma razão, e uma delas é a que faltava ao ADR 0004.

**O estimador é coordenada, e é obrigatório.** O `0009:17` decide: *"O estimador da afirmação de orçamento é o P95. O P50 continua reportado, como latência típica; nenhum ocupa o lugar do outro."* Um limite declarado contra o orçamento e lido no P50 não é conferível, e o `0009:11` registra essa exata incoerência como motivo da convenção — o número de 310 ns/char que circula como custo da normalização é o P50, enquanto o artefato publica a coluna P95.

**A regra, dita uma vez para ser portável:** gatilho de regressão lê P50, afirmação de orçamento lê P95. A razão é que regressão compara uma medição com o próprio passado, onde o valor típico é o sinal estável, enquanto afirmação de orçamento compara com uma promessa, onde é a cauda que pode quebrá-la. Isso não inventa dois regimes — é o que o `0009:17` já desenha ao manter os dois reportados sem que um ocupe o lugar do outro.

Há ainda uma razão prática, e ela é verificável: **o registro tem linha de base em P50 e não em P95** para esta grandeza — 13,96 ns/char com um padrão, 23,08 e 25,52 com dois. Detector de regressão sem histórico no mesmo estimador não detecta nada.

**O padrão é coordenada do primeiro termo.** Sondagem com padrões hipotéticos mediu o custo marginal do terceiro padrão em cerca de **1,6 vezes** o do segundo. Um limite sobre a média é cego a um padrão caro entre baratos, que é precisamente a regressão que o termo por padrão existe para pegar — portanto ele é lido no **padrão individual mais caro**.

A dispersão sondada **autoriza nomear a coordenada e não autoriza fixar o número a partir dela**: os padrões sondados são aproximações, e o que a sondagem estabelece é que padrões diferem entre si, não quanto.

### O primeiro termo, por padrão

**Nenhum padrão de reconhecimento, isoladamente, pode custar mais de 20 ns/char na varredura sem candidatos, em 10.000 caracteres, lido no P50 e no padrão mais caro.**

O estimador é o P50 porque este termo não é afirmação de orçamento: é detector de regressão, e o `0009:17` mantém o P50 reportado como latência típica justamente para esse uso. Nenhum ocupa o lugar do outro.

O número é derivado e não escolhido. A diferença entre a varredura de um padrão e a de dois, medida com os dois padrões de produção, é de **8,4 a 11,1 ns/char** conforme a execução, e o limite é aproximadamente o dobro dela.

**De que é essa margem, dito com precisão, e são duas margens com duas bases.** A primeira redação deste documento dizia apenas "2× sobre o custo do padrão medido". A frase é verdadeira sobre o padrão de que o número foi derivado — o e-mail, cujo custo marginal é de 8,4 a 11,1 ns/char — e o termo não é lido nele: o `0015:58` manda ler no **padrão individual mais caro**, que é outro. As duas margens, cada uma na sua base:

* **2× sobre o custo marginal do segundo padrão**, que é a base da derivação: `20 / 11,1 = 1,80×` no pior caso da faixa e `20 / 8,4 = 2,38×` no melhor;
* **aproximadamente 1,4× sobre a varredura de um padrão**, que é a base da leitura: `20 / 13,96 = 1,43×`, com os 13,96 do artefato de `dia_04_pii_N_10_000.txt:25`, no commit `443b8e1`;
* e **aproximadamente 1,1×** sobre um padrão que esteja na dispersão sondada: `11,1 × 1,6 = 17,8`, 11% abaixo do limite.

A margem é confortável contra repetição do que já existe e apertada contra um padrão caro — o que é a propriedade pretendida, já que é o padrão caro que o termo existe para pegar. O que a primeira redação errou não foi o número, foi anunciar a margem da base derivada como se fosse a da base lida. **A troca de base nasceu aqui e não é defeito herdado:** o `0004:66` deriva o gatilho de 30 e lê a margem contra o que ele de fato media — `30 / 13,96 = 2,15×` —, de modo que "o ADR 0004 já fazia assim" não se sustenta.

**13,96 e 14,24 não são a mesma grandeza.** O primeiro é a varredura do detector com um spec só, e inclui o laço sobre `_SPECS` e o acesso ao texto normalizado; o segundo é o padrão chamado diretamente, como o instrumento do `db28b7b` o mede. Elas concordam em duas casas, e essa concordância é medição e não identidade — por isso a margem acima é ancorada no artefato, e o custo isolado entra abaixo como confirmação.

**A dispersão medida no P50, que se lê junto com a margem.** Quatro execuções de rascunho do instrumento novo, no mesmo código e no mesmo texto, em 10.000 caracteres, leram o padrão de CPF em **14,24 / 14,24 / 17,44 / 14,17 ns/char** — 23% de dispersão, e a terceira imprimiu `87,20% do gatilho por padrão`, a 2,56 ns/char de disparar sem nada ter mudado. O `0015:60` escolhe o P50 porque ele caracteriza o código e não o ambiente; essa dispersão não contradiz a escolha, mostra que **nesta máquina o P50 ainda não cumpre esse papel**.

A consequência é assimétrica entre os dois termos, e é o que torna a execução conforme mais urgente aqui do que lá: leitura contaminada do termo total serve de um lado só, como cota superior, porque contaminação infla; leitura contaminada do termo por padrão não serve de lado nenhum, porque pode subestimar um padrão caro **e** pode disparar sozinha contra um barato.

### O segundo termo, total, e por que o primeiro sozinho seria defeituoso

**A varredura do detector de PII, somados todos os padrões, não pode consumir mais de 10% do orçamento de 15 ms em 10.000 caracteres — isto é, 1,5 ms, equivalente a 150 ns/char, lido no P95.**

O `0012:145` registra, sobre a admissão de formas de telefone: *"custo unitário limitado vezes taxa ilimitada dá total ilimitado, de modo que 'barato' sozinho não autoriza admissão alguma."* Um gatilho por unidade sem cota de unidades reinstala, um nível acima, exatamente o argumento que aquele registro recusou: cinco padrões a 11 ns/char dão 55, e todos estariam "dentro do gatilho".

**O tamanho deste termo é 10.000 caracteres e não pode ser outro.** O `0009:19` qualifica a afirmação de orçamento por tamanho: *"o pipeline adiciona menos de 15 ms, no P95, para prompts de até 10.000 caracteres. Acima disso a latência não é afirmada."* Declarar uma cota de 15 ms em 30.000 caracteres seria ancorar a cota num tamanho em que o orçamento não existe — lá a normalização sozinha custaria cerca de 22,2 ms no P95 pela razão de escala sondada (`0009:92`), e a porcentagem perderia sentido.

**A cota é derivada de uma parcela medida, e não de projeção.** A tabela de parcelas do `0009:36-40` publica, no P95 e no pior conteúdo, que a detecção de PII inteira — varredura mais a validação de 223 candidatos — custa **1,34 ms, ou 8,9% do orçamento**. A cota deste registro diz que **a varredura sozinha, em texto sem casamento algum, nunca pode custar mais do que o detector inteiro custa hoje no seu pior caso medido**, arredondado para 10%.

**A âncora é o valor congelado daquele artefato, e não a parcela de PII a qualquer tempo.** Os 1,34 ms são a leitura de `benchmarks/resultados/dia_04_pii_N_10_000.txt:28`, no commit `443b8e1`. A distinção é necessária porque **a varredura é componente da parcela que a ancora**: no mesmo artefato, o cenário `sem_candidato` custa 182.300 ns no P95 (`:25`), que são 13,6% dos 1.337.100 ns do `cpf_valido`, e os outros 86,4% são a validação dos 223 candidatos. Nessa proporção a acoplagem é fraca, mas a cota é precisamente a permissão para a varredura crescer cerca de 8×, e nesse ponto ela passaria a dominar a parcela que a limita — âncora e limitado convergiriam no exato limite que a âncora autoriza. Por isso, dito na direção que importa: **parcela maior numa remedição futura não é, por si, razão para a cota subir**, em especial se ela cresceu por conta da própria varredura. O gatilho correspondente faz a cota voltar à pauta; não a faz acompanhar.

Ancorar apenas no componente de validação — 1,15 ms, ou 7,70% do orçamento — eliminaria a autorreferência de vez, ao custo do arredondamento limpo para 10%. A cláusula acima é mais barata e preserva o número.

| parcela, em P95 e 10.000 caracteres | ns/char | ms | do orçamento | regime |
|---|---|---|---|---|
| normalização, artefato do dia 3, pior cenário | 824 | 8,24 | 55% | medido |
| detecção de PII inteira, `0009:36` | — | 1,34 | 8,9% | medido |
| varredura com um padrão, artefato do dia 4 | 18,2 | 0,18 | 1,2% | medido |
| **limite deste registro** | **150** | **1,50** | **10%** | derivado da parcela de PII |

**O teto fica 8,2× acima da varredura do artefato de um padrão — `150 / 18,23` —, e isso é propriedade do instrumento e não defeito dele.** Um teto de orçamento não é um detector de regressão: ele existe para impedir que a soma cresça sem limite, e por isso tem de ficar longe do estado atual e acima da cobertura já decidida. Quem pega regressão é o primeiro termo, com margem de 2× sobre medição. Os dois instrumentos têm distâncias diferentes do presente porque respondem a perguntas diferentes, e confundi-las foi o erro da primeira redação deste documento, que derivava o teto de uma projeção multiplicada por dois.

**A cobertura entra nessa justificativa como premissa, e por isso ampliá-la é gatilho.** A defensabilidade dos 150 ns/char depende de o teto ficar acima dos cinco tipos que o ADR 0012 decidiu; admitir um sexto tipo altera a premissa, e nada no registro faria o número voltar à pauta sem o gatilho correspondente.

**Nota de consistência, refeita em 31/12/2026 sobre medição em vez de razão.** A redação anterior projetava os cinco padrões a partir da razão P95/P50 de 1,31, chamando-a de única observação limpa; o artefato `dia_07_pii_por_padrao_N_10_000.txt` deu uma segunda observação conforme, de 2,93, e a premissa deixou de existir. No lugar dela entra medição direta: os dois padrões de produção leem **67,94 ns/char no P95**, 45,29% do teto, e os padrões isolados leem 38,92 e 24,01. Resta premissa única e nomeada — que os três padrões que faltam custem na ordem dos dois que existem —, e **ela não participa da derivação do número**: a nota serve para mostrar que o teto não inviabiliza a cobertura já decidida, não para justificá-lo.

A razão P95/P50 **não é tratada como constante**, e os próprios dados impedem: ela vale 1,31 no artefato de um padrão, 2,77 a 2,92 nos rascunhos de dois e **2,93 no artefato de dois**, uma diferença de 2,2× entre os extremos. Existem hoje duas observações conformes ao protocolo e elas discordam entre si — o que elimina a leitura de que a de 1,31 seria a única utilizável, sem produzir constante alguma no lugar.

### Uma alternativa de derivação que foi considerada e não funciona

Ancorar o teto numa regra derivada em vez de num número — algo como *"o total não pode exceder duas vezes a soma dos padrões medidos individualmente"* — teria a vantagem de não depender de projeção nem de constante, na forma que o `0014:78` usa para o fator do critério de falso positivo.

**Ela não serve aqui porque não limita crescimento.** A varredura total é aproximadamente a soma das varreduras individuais, de modo que acrescentar padrões faz crescer os dois lados da comparação na mesma proporção: a regra ficaria satisfeita com cinco padrões e com cinquenta. Ela mede composição — se juntar padrões acrescenta sobrecarga além da soma — e isso é uma pergunta legítima e outra. Como teto, reinstalaria exatamente o `0012:145` uma camada acima, que é o defeito que o segundo termo existe para impedir.

O teto precisa ser ancorado em algo que **não** cresça com o número de padrões, e no repositório isso é o orçamento.

### Como esta cota não deve ser somada às outras

As porcentagens da tabela acima **não particionam o orçamento** e não devem ser somadas para concluir quanto "resta". O `0009:42` registra por quê: *"A soma é duplamente conservadora… o P95 de uma soma é menor que a soma dos P95 salvo caudas perfeitamente correlacionadas."* Cada parcela entra no pior cenário de conteúdo **e** no pior percentil, de modo que são cotas superiores independentes e não fatias.

A observação é registrada aqui porque a leitura errada é atraente e leva à conclusão oposta: somar 55% da normalização com 17% da camada de tokens e 10% desta cota sugeriria um orçamento quase cheio, quando as três são cotas superiores que não ocorrem juntas.

### As duas leituras, reunidas

| termo | limite | tamanho | caminho | estimador | padrão |
|---|---|---|---|---|---|
| por padrão | 20 ns/char | 10.000 caracteres | cenário `sem_candidato` | P50 | o individual mais caro |
| total | 150 ns/char, ou 1,5 ms | 10.000 caracteres | cenário `sem_candidato` | P95 | soma de todos |

**Os dois termos nasceram declarados e nenhum dos dois era conferível por artefato**, por motivos diferentes e com remédios diferentes: o termo por padrão porque o benchmark media o detector inteiro e não o padrão isolado, remediado pela cláusula do padrão falho enquanto o instrumento não existisse; o termo total porque o P95 de dois padrões inflava por ambiente, e o remédio que se prescreveu então foi uma execução em máquina quieta.

**O primeiro remédio chegou em 30/12/2026, no `db28b7b`. O segundo não chegou e foi retirado**, pelo que a seção "A medição que falta" registra: máquina quieta não é obtível rodando o protocolo. No lugar dele veio, em 31/12/2026, uma execução **conforme** — que não é a mesma coisa que quieta —, o artefato `dia_07_pii_por_padrao_N_10_000.txt`, e com ela os dois termos passaram a ter leitura conforme ao protocolo, os dois passando, em 69,45% e 45,29% dos respectivos limites. **O que continua pendente não é mais a conferência, é a explicação da cauda**, e a seção "A medição que falta" diz por quê.

Isso é dito aqui, e não apenas descoberto por quem reunir as duas seções que o detalham, porque limite declarado e inconferível é resultado — a forma que o ADR 0014 deu ao assunto ao declarar reprovação em vez de ausência de resultado. E, pela mesma razão, resultado que muda é corrigido aqui em vez de virar história — por isso são dois parágrafos e não um: o primeiro diz o estado em que o documento nasceu, no passado, e o segundo diz o de hoje, com as datas e os commits que separam os dois.

### A cláusula do padrão falho, sem a qual o primeiro termo não dispara

Até o `db28b7b`, o benchmark media o detector inteiro e não media padrão isoladamente. Sem uma cláusula, o primeiro termo teria número e não teria instrumento — e gatilho sem instrumento não falha, que é o defeito que este registro existe para consertar, em outra forma.

**Enquanto o instrumento não reportar custo por padrão, a admissão de um padrão novo exige sondagem calibrada do custo isolado dele, e padrão admitido sem essa sondagem conta como excedido.**

É a forma do `0014:40`, onde padrão sem limiar registrado conta como reprovado e não como "não avaliado". Aqui o que falta é o instrumento e não o número, mas a consequência de omitir seria a mesma, e o remédio é o mesmo: a ausência é ruidosa em vez de silenciosa.

**O instrumento passou a existir em 30/12/2026, no `db28b7b`**, e a cláusula muda de forma sem mudar de efeito: a sondagem calibrada deixa de ser necessária, porque o próprio benchmark mede cada padrão de `_SPECS` isoladamente, e o que a cláusula passa a exigir é a execução dele. Padrão admitido sem essa execução continua contando como excedido. A conferência por artefato, que o `db28b7b` não resolvia, chegou no dia seguinte com o `dia_07_pii_por_padrao_N_10_000.txt` — por isso os dois parágrafos acima ficam como estão, descrevendo o estado em que o termo nasceu.

## O que a medição refutou

### A alternância em uma expressão só

A saída arquitetural considerada antes desta decisão era substituir a varredura por padrão por **uma expressão com alternância e grupos nomeados**, com o ramo identificado pelo nome do grupo. Ela foi medida e é **pior em todos os tamanhos**:

| padrões | varreduras separadas | alternância |
|---|---|---|
| 1 | 13,2 ns/char | 21,2 ns/char |
| 2 | 23,1 ns/char | 45,8 ns/char |
| 3 | 39,0 ns/char | 54,4 ns/char |
| 5 | 59,6 ns/char | 96,7 ns/char |

O mecanismo é que o motor de expressões regulares paga a tentativa de cada ramo em cada posição, e padrões ancorados em `\b` não amortizam entre si.

O resultado é negativo e por isso vale registrar: ele fecha a bifurcação que precisaria ser decidida antes do telefone e preserva a forma de `_SPECS` como um spec por padrão de reconhecimento, com o que a obrigação do `0014:151` — um `rule_id` por padrão, com teste de unicidade — continua satisfeita pelo mecanismo que já existe, sem migrar para nomes de grupo.

### O pré-filtro, que ajuda e por isso não serve

A segunda alternativa era um pré-filtro: antes de varrer, o detector examina o texto uma vez e decide quais padrões rodar — sem `@` não roda o padrão de e-mail, sem dígito não rodam os padrões numéricos.

O texto do cenário `sem_candidato` do benchmark (`bench_pii.py:82-86`) **não contém dígito nem arroba**. Com o pré-filtro, nenhum padrão rodaria nesse cenário e o custo medido iria a quase zero.

**O pré-filtro portanto ajudaria, e é exatamente por isso que ele não pode ser a resposta a este gatilho.** O limite ficaria satisfeito por propriedade da amostra e não do trabalho: um pré-filtro que pula a varredura no cenário medido não satisfaz o gatilho, esvazia o gatilho.

Ele não está descartado como otimização. Fica condicionado a motivo medido e a uma obrigação registrada aqui: **se for implementado, o texto do cenário `sem_candidato` tem de mudar junto**, passando a conter dígitos que não sejam candidatos, ou o cenário deixa de medir varredura. O corpus congelado de `datasets/pii_corpus.jsonl` já tem essa forma, com mil sequências de onze dígitos que não são CPF.

## O regime de evidência deste registro

Os números deste documento vêm de três fontes, e a distinção importa para o que cada uma autoriza:

1. **Artefato de benchmark**, sob o protocolo do ADR 0009: os 13,96 ns/char no P50 e 18,23 no P95 com um padrão, em `dia_04_pii_N_10_000.txt`; os 23,17 no P50 e 67,94 no P95 com dois padrões, mais as leituras isoladas de 13,89 e 8,50, em `dia_07_pii_por_padrao_N_10_000.txt`, commit `77f1f6d`; e os 824 ns/char no P95 da normalização, em `dia_03_normalizer_N_10_000.txt`.
2. **Execução de rascunho** do mesmo benchmark, que o `9a50efe` tornou possível sem custar artefato: os 23,08 e 25,52 ns/char no P50 com dois padrões, em 22/12/2026, sobre o commit `4e26c73`; e as quatro execuções do instrumento por padrão em 30/12/2026, que leram o CPF em 14,24 / 14,24 / 17,44 / 14,17 e o e-mail em 8,90 / 9,13 / 9,16 / 9,48 ns/char.
3. **Medição fora do protocolo**: a tabela de alternância, a de três e cinco padrões, e a dispersão de 1,6×. Feitas com `min(timeit.repeat())` sobre nove séries de duzentas repetições, em texto de 10.000 caracteres sem casamento.

**A terceira categoria não é sondagem no sentido do `0010:167`**, que define sondagem como medida *sob o protocolo do ADR 0009* e não publicada em artefato. O mínimo não é P50 nem P95: é o estimador mais otimista possível, construído para excluir ruído de ambiente. Ela é medição **não conforme** ao protocolo, e por isso precisa de licença própria.

**A licença é a concordância nos pontos que o registro contém, e não a técnica empregada.** A medição não conforme lê 12,9–13,0 ns/char com um padrão, contra os 13,96 do artefato, e 21,4–24,0 com dois, contra os 23,08 e 25,52 do rascunho. Concordar nos dois pontos existentes é o que licencia usá-la nos pontos que não existem. Se ela fosse conforme ao protocolo, concordar seria esperado e não seria evidência de nada.

### Dois filtros, e nenhum contém o outro

Uma medição anterior desta mesma questão foi descartada, e o motivo é instrutivo porque foram dois critérios distintos, aplicados nessa ordem:

1. **Incoerência interna.** A primeira tabela mediu dois padrões mais caros que três. Isso é detectável sem registro nenhum e foi o que disparou o descarte.
2. **Discordância com o registro.** A mesma medição lia aproximadamente o dobro do artefato oficial — o que só se percebe tendo o registro à mão, e o que foi notado depois.

Os dois são necessários. O primeiro não pega uma medição internamente consistente e ainda assim errada, que foi o caso de uma sondagem anterior com `perf_counter`: coerente por dentro e 2× fora. O segundo não pega o que não tem ponto de comparação no registro, que é a situação de três e cinco padrões.

### A medição que falta

**O P95 do detector com dois padrões passou a estar medido em 31/12/2026**, no artefato `dia_07_pii_por_padrao_N_10_000.txt`, commit `77f1f6d`: 67,94 ns/char, que são 45,29% do teto, com margem de 2,21×. Os dois termos deste registro têm, desde então, leitura conforme ao protocolo — o termo por padrão em 13,89 ns/char, 69,45% do gatilho e margem de 1,44×.

**O que o artefato não resolveu foi a inflação do P95, e ele a atribui ao ambiente por eliminação.** As duas execuções de rascunho liam 67,5 e 70,6 contra 18,23 do artefato de um padrão, e a hipótese de que o salto viesse de *haver dois padrões* está refutada pelo próprio artefato novo, que mede cada padrão isoladamente:

| leitura em 10.000 caracteres | P50/char | P95/char | razão |
|---|---|---|---|
| detector, dois padrões | 23,17 | 67,94 | 2,93 |
| `pii.cpf.v1` sozinho | 13,89 | 38,92 | 2,80 |
| `pii.email.v1` sozinho | 8,50 | 24,01 | 2,83 |
| artefato de um padrão, `443b8e1` | 13,96 | 18,23 | 1,31 |

Um padrão sozinho, nesta execução, infla quase tanto quanto o detector inteiro. Se a causa fosse a quantidade de padrões, a leitura isolada não teria a inflação — e tem.

**O remédio que este documento prescrevia não é obtível, e é ele que cai, não o diagnóstico.** A redação anterior dizia *"enquanto não houver execução em máquina quieta"*. Rodar o protocolo não produz máquina quieta: **o ADR 0009 não contém exigência de máquina ociosa**, e isso é ausência estabelecida por varredura do documento, não por uma linha dele — o `0009:123` é a frase mais próxima e é descritiva, registrando que os artefatos foram produzidos em Windows 11 com Python 3.14, sem prescrever condição alguma de carga. "Quieta" era redação deste registro, sem instrumento que a produza nem definição que a verifique, e a execução conforme de 31/12 veio com a inflação intacta — o que mostra que a exigência não era alcançável pelo caminho que ela mesma indicava.

**O que falta, nomeado com precisão, é régua de cauda.** O projeto tem régua de ambiente declarada: a faixa de **±23% do `0007:55`**, uma aproximação conservadora sobre duas execuções, e o `0009:144` registra que ela foi *"observada em medianas"*. Lida contra as medianas desta grandeza, ela já responde alguma coisa: as seis leituras do padrão de CPF em 10.000 caracteres vão de 13,89 a 17,44, **+25,6%** sobre a menor, e as seis do detector vão de 23,17 a 32,95, **+42,2%** — as duas acima da faixa que o projeto atribui a ambiente. **Com uma qualificação que muda o que a comparação vale:** a régua do `0007:55` foi construída entre duas execuções conformes, e estas comparam o artefato conforme contra execuções de rascunho. Não existe hoje par conforme-contra-conforme desta grandeza, porque os 13,96 do `443b8e1` medem o detector de um padrão e não o padrão isolado. O excesso está afirmado sobre as observações que existem, e não sobre a máquina: dizer que o ambiente desta máquina excede a régua seria constante tirada de tabela de amostras, que o `0009:21` recusa. Para a razão P95/P50 não há régua nenhuma no registro, e é isso que impede dizer se 2,80 é ambiente ou é a cauda normal desta grandeza. Enquanto a régua de cauda não existir, a inflação fica **registrada e não explicada**, e as duas leituras conformes de 31/12 valem como estão: a do termo total como cota superior, pelo argumento de direção do ruído, e a do termo por padrão sem essa proteção.

## Consequências

* O detector de PII permanece com **uma varredura por padrão de reconhecimento**, e `_SPECS` permanece com um spec por padrão.
* A admissão de cada novo tipo pelo ADR 0012 passa a ter custo conferível antes da implementação, e a cláusula do padrão falho torna a omissão ruidosa.
* O gatilho de 30 ns/char do ADR 0004 deixa de ser lido contra o detector multi-padrão. Permanece no documento, válido como registro do que foi medido para o detector de um padrão.
* ~~**O benchmark precisa passar a reportar custo por padrão** para que o primeiro termo deixe de depender de medição não conforme.~~ **Feito em 30/12/2026, no `db28b7b`**, e conferido por artefato em 31/12/2026.
* ~~**O benchmark precisa de uma execução em máquina quieta** para que o P95 de dois padrões exista, e com ele a distância até o segundo limite.~~ **O P95 existe desde 31/12/2026, e a distância é de 2,21×.** A máquina quieta sai da lista por não ser obtível pelo protocolo; no lugar dela entra a régua de cauda, abaixo.
* **Falta régua declarada para dispersão de cauda.** A de ±23% do `0007:55` é sobre medianas, e as medianas desta grandeza já a excedem — 25,6% no padrão isolado e 42,2% no detector, com a ressalva de que essas comparações são conforme contra rascunho e não o par conforme que a régua usa. Sem régua de cauda, a razão P95/P50 de 2,80 fica registrada e não explicada.
* **Falta uma segunda execução conforme** da mesma grandeza, que é o que torna a comparação com a régua do `0007:55` igual à construção dela, e com isso responde se a razão de 2,80 é cauda normal desta máquina.

## Gatilhos de reavaliação

* **Qualquer padrão de reconhecimento isolado exceder 20 ns/char** no P50, na varredura sem candidatos, em 10.000 caracteres.
* **A soma dos padrões exceder 150 ns/char no P95**, equivalente a 1,5 ms em 10.000 caracteres, ou 10% do orçamento de 15 ms.
* **A parcela de detecção de PII do `0009:36` ser remedida e sair da faixa de 8,9% do orçamento.** A cota de 10% é a elevação dessa parcela ao estatuto de teto da varredura sozinha; se o número que a origina mudar, a cota volta à pauta com ele — voltar à pauta, e não acompanhar, pela cláusula da âncora congelada.
* **A cobertura de PII do ADR 0012 ser ampliada além dos cinco tipos**, caso em que a distância entre o teto e a cobertura, que é parte da justificativa da cota, tem de ser refeita contra a cobertura nova.
* **Um padrão ser admitido sem medição do custo isolado dele**, caso em que ele conta como excedido pela cláusula do padrão falho — por sondagem calibrada antes do `db28b7b`, por execução do próprio benchmark depois dele.
* **O pré-filtro ser implementado**, caso em que o texto do cenário `sem_candidato` tem de ser substituído por um que contenha dígitos não candidatos.
* ~~**O benchmark passar a reportar custo por padrão**, caso em que o primeiro termo deixa de depender de medição não conforme e passa a ser conferível por artefato.~~ **Disparado e atendido em 30/12/2026, no `db28b7b`**, com a emenda da margem registrada acima. A segunda metade dele, a conferência por artefato, foi atendida em 31/12/2026 pelo `dia_07_pii_por_padrao_N_10_000.txt`, no commit `77f1f6d`.

## Relação com decisões anteriores

**ADR 0004.** Não é corrigido. O gatilho de 30 ns/char fica como está, e este registro nomeia o estado dele: satisfeito para o sujeito que mediu, aposentado para o detector multi-padrão. A contradição entre o `0004:59` e o `0004:74` fica registrada aqui e não é editada lá, pela mesma razão que o `0014:208` deu.

**ADR 0009.** A convenção de medição é aplicada e não redecidida, em cinco pontos: o estimador de afirmação de orçamento é o P95 (`0009:17`), o tamanho em que o orçamento é afirmado é 10.000 caracteres (`0009:19`), uma tabela de amostras descreve dispersão e não estrutura (`0009:21`), a parcela de PII medida é a origem da cota (`0009:36`), e as parcelas são cotas superiores independentes que não se somam (`0009:42`). A regra portável de qual estimador serve a qual uso é redação deste registro sobre o que o `0009:17` já decide, e a terceira categoria de evidência é acréscimo próprio, não extensão do `0010:167`.

**ADR 0012.** A cobertura decidida lá é o que torna este registro necessário: cinco tipos, e o telefone com cinco padrões. O `0012:145` é aplicado ao desenho do gatilho, um nível acima daquilo que ele regia. A cobertura é também premissa da cota total, que foi dimensionada para ficar acima dela — por isso ampliá-la é gatilho de reavaliação deste registro, e não só daquele.

**ADR 0014.** A unidade é a mesma — o padrão de reconhecimento, não o tipo —, e pela mesma razão: é a unidade em que o `rule_id` é emitido e, portanto, a única em que a medição é atribuível. A cláusula do padrão falho é a forma do `0014:40` aplicada a instrumento ausente em vez de limiar ausente. Os dois registros governam grandezas diferentes sobre a mesma unidade.
