# Fontes de dados

Resultado do teste das fontes públicas feito em 2026-12-08, por requisição HTTP direta a cada endpoint. Serve de
insumo para os conectores da rodada de ingestão. Nada aqui é contrato: antes de codar um conector, rode a skill
`contrato-externo` e cite a fonte de cada campo.

Regras do projeto para fonte externa:
- Toda fonte tem um mock em `mocks/` com o mesmo contrato, e a mesma suíte de contrato roda no mock e na fonte real.
- Fonte real e mock são dois adaptadores da porta `FonteDeDados`.
- Cada conector tem timeout, bulkhead, circuit breaker, retry e limite de taxa próprios (`docs/arquitetura.md`, seção
  9).

## Limites do teste

- As respostas grandes do INMET e do IBGE foram truncadas pela ferramenta de leitura. **A contagem de registros não foi
  confirmada.**
- Falhas transitórias foram repetidas uma vez e depois abandonadas.
- "Sem limite declarado" significa que nenhuma página de documentação foi lida, não que não exista limite.

## Fontes que responderam

| Fonte | Endpoint testado | HTTP | Auth | Formato | Limite e termos | Veredito |
|---|---|---|---|---|---|---|
| Open-Meteo, previsão | `https://api.open-meteo.com/v1/forecast?latitude=-30.03&longitude=-51.23&hourly=precipitation,temperature_2m&forecast_days=2` | 200, dado real (ponto ajustado para -29.98, -51.19; precipitação em mm e temperatura em °C por hora) | sem chave no uso não comercial | JSON (CSV e XLSX também) | ver "Termos do Open-Meteo" | direto |
| Open-Meteo, vazão | `https://flood-api.open-meteo.com/v1/flood?latitude=-30.03&longitude=-51.23&daily=river_discharge` | 200, dado real (m³/s, diário) | sem chave | JSON | mesmos termos | direto. É saída de modelo, não medição de régua |
| INMET, estações | `https://apitempo.inmet.gov.br/estacoes/T` | 200, lista JSON de cerca de 260 KB, lida em parte | sem chave observada | JSON | sem limite declarado | direto. Filtrar `SG_ESTADO = RS` |
| INMET, avisos ativos | `https://apiprevmet3.inmet.gov.br/avisos/ativos` | 200, JSON com listas `hoje` e `futuro` | sem chave observada | JSON | sem limite declarado | direto. Boa base para o painel de alertas |
| IBGE, municípios do RS | `https://servicodados.ibge.gov.br/api/v1/localidades/estados/43/municipios` | 200, cerca de 226 KB | sem chave | JSON | sem limite declarado | direto |
| IBGE, malhas | `https://servicodados.ibge.gov.br/api/v3/malhas/estados/43?formato=application/vnd.geo+json&intrarregiao=municipio` | 200, GeoJSON de cerca de 3,8 MB | sem chave | GeoJSON | sem limite declarado | direto. Guardar em cache local por causa do tamanho |
| IBGE, Censo 2022 (agregado 4714) | `https://servicodados.ibge.gov.br/api/v3/agregados/4714/metadados` | 200, metadados (variável 93 = população residente) | sem chave | JSON | sem limite declarado | direto para metadados. **O endpoint de valores não foi testado** |

Campos vistos nas respostas (parciais):
- INMET estações: `CD_ESTACAO`, `DC_NOME`, `VL_LATITUDE`, `VL_LONGITUDE`, `SG_ESTADO`, `CD_SITUACAO` (Operante ou
  Pane).
- INMET avisos: `descricao`, `severidade`, `data_inicio`, `poligono` (GeoJSON em texto), `municipios` (no formato
  "Nome - UF (código IBGE)").
- IBGE malhas: `FeatureCollection` de polígonos, com `codarea` (código IBGE de 7 dígitos).

## Termos do Open-Meteo

Fonte: página de termos do próprio Open-Meteo, lida em 2026-12-08.
- O plano gratuito vale só para **uso não comercial**. Assinatura ou anúncio no produto já o torna comercial.
- Limites do plano gratuito: menos de 10.000 chamadas por dia, 5.000 por hora e 600 por minuto.
- Os dados saem sob CC-BY 4.0.

Consequência: o protótipo pode usar direto. Uma versão vendida ao cliente precisa de plano pago ou de outra fonte. A
decisão comercial é do Gustavo.

## Fontes que falharam ou não têm API

| Fonte | O que foi tentado | Resultado | Veredito |
|---|---|---|---|
| INMET `alertas2` (CAP/RSS) | `https://alertas2.inmet.gov.br/` | falhou duas vezes com `ECONNRESET`; nenhuma URL de CAP ou RSS encontrada | usar o JSON de `apiprevmet3` |
| IBGE, página de documentação | `https://servicodados.ibge.gov.br/api/docs` | 403 | não é necessária; os endpoints respondem |
| ANA, telemetria SOAP | `https://telemetriaws1.ana.gov.br/ServiceANA.asmx` | 200, página com a lista de operações (`ListaEstacoesTelemetricas`, `DadosHidrometeorologicos`, `HidroSerieHistorica`). **Nenhuma operação foi chamada** | mock, até alguém testar uma operação |
| ANA, HidroWebService | `https://www.ana.gov.br/hidrowebservice/swagger-ui/index.html` | timeout e depois 503. Exigência de token desconhecida | mock |
| CEMADEN | `http://sjc.salvar.cemaden.gov.br/.../getJson2.php?uf=RS` e `https://sws.cemaden.gov.br/PED/rest/` | o primeiro host não resolve no DNS; o segundo devolveu 404 | mock |
| S2iD | `https://s2id.mi.gov.br/` | 200, só HTML. Aplicação com login. **Sem API** | mock ou exportação manual de CSV/XLSX |
| Atlas Digital de Desastres | `https://atlasdigital.mdr.gov.br/` | 200, página inicial. Diz cobrir 1991 a 2025 e tem "Downloads" no menu. **A URL de download não foi encontrada** | download manual; confirmar a página no navegador |

Não testados: NASA FIRMS, INPE Queimadas e USGS.

## Dados sem fonte identificada

Estes itens constam da descrição do projeto e não têm fonte pública verificada. No protótipo entram como mock.
- Mapas de áreas de risco e manchas de inundação.
- Abrigos, hospitais, escolas e outros serviços essenciais.
- Indicadores de vulnerabilidade social e de capacidade de resposta dos municípios.
- Radar e satélite.

A escolha das fontes definitivas depende da equipe de meteorologistas, hidrólogos e geólogos, que ainda não foi
ouvida.

## Resumo para o planejamento

- **Direto:** Open-Meteo (previsão e vazão), INMET (estações e avisos), IBGE (municípios, malhas, metadados do Censo).
- **Mock:** CEMADEN, S2iD, ANA, áreas de risco, abrigos e hospitais.
- **A confirmar antes de usar:** valores do Censo no agregado 4714, operações SOAP da ANA, página de downloads do Atlas
  Digital.
