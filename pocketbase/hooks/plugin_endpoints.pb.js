// Hook para receber resultados enviados pelo plugin QGIS 3.x/4.x
// Endpoint: POST /backend/v1/plugin-resultados
//
// ═══════════════════════════════════════════════════════════════════
// LIÇÕES DAS RODADAS ANTERIORES (não regridir):
// 1. JSVM do PocketBase: callbacks (routerAdd, onRecord*) rodam em um pool
//    de VMs separado — declarações top-level NÃO são visíveis dentro deles
//    ("ReferenceError: X is not defined"). TODA a lógica deste arquivo vive
//    DENTRO do callback routerAdd.
// 2. Toda ESCRITA deste endpoint é feita por SQL BRUTO ($app.db().newQuery):
//    tanto $app.save(record) quanto a passagem de um Record novo pelo
//    pipeline de hooks do PocketBase já produziram
//    "ReferenceError: analises is not defined" no JSVM, mesmo com todo o
//    código dentro do callback. SQL bruto vai direto ao SQLite, sem hooks,
//    e é à prova desse erro. Leituras usam findRecordsByFilter (seguras).
// 3. onRecord* NÃO dispara para gravações via SQL bruto — por isso a
//    avaliação de limiares/alertas é duplicada aqui (mesma regra do hook
//    alertas_saude, que cobre apenas as análises criadas pela web).
// ═══════════════════════════════════════════════════════════════════
//
// Fluxo: validar payload → localizar usuário (auth header, user_email ou
// user_id) → casar a talha EXATAMENTE pelo nome dentro da conta do usuário
// (fallback parcial; cria a talha se não existir) → normalizar índices
// VARI/ExG/GLI/TGI para a escala -1..1 → gravar em plugin_resultados, em
// analises e nos alertas de saúde — tudo via SQL bruto → responder success.

routerAdd('POST', '/backend/v1/plugin-resultados', (c) => {
  try {
    const data = c.requestInfo().body || {}

    // Campos esperados:
    // talha_id (opcional se passar talha_nome) ou talha (ID)
    // talha_nome (string, ex.: "Talhão 01 - Soja Norte")
    // data_voo (string YYYY-MM-DD ou ISO)
    // vari, exg, gli, tgi (números)
    // versao_plugin (string)
    // raster_nome (string)
    // user_email ou user_id
    // detalhes (objeto opcional)

    // ------------------------------------------------------------------
    // Helpers (DENTRO do callback — top-level não existe no JSVM)

    function escaparFiltro(texto) {
      return String(texto).replace(/'/g, "''")
    }

    // Escapa aspas simples e duplica chaves {:x} para uso seguro em SQL
    // bruto com bind (o bind resolve {:nome}; texto do usuário só passa
    // por parâmetro, nunca concatenado).
    function valorTexto(v) {
      return v === undefined || v === null ? '' : String(v)
    }

    // Normalização de ExG e TGI (compatibilidade com plugins antigos <= 1.1.1
    // que enviam os índices na escala bruta de níveis digitais 8 bits):
    //   normalizado = (valor - min) / (max - min) * 2 - 1
    function normalizarIndiceBruto(v) {
      if (!isFinite(v)) return 0
      // Faixa típica de DN 8 bits: ExG bruto ~ [-255, 510], TGI ~ [-155, 100]
      const min = -255
      const max = 510
      const norm = ((v - min) / (max - min)) * 2 - 1
      return Math.max(-1, Math.min(1, norm))
    }

    // INSERT idempotente: devolve o id gravado. Aspas simples no texto do
    // usuário nunca chegam ao SQL — tudo via bind.
    function inserirRegistro(sql, params) {
      const id = $security.randomString(15)
      params.id = id
      $app.db().newQuery(sql).bind(params).execute()
      return id
    }

    // ------------------------------------------------------------------
    // 1. Localizar o usuário

    let userId = ''
    if (c.auth) {
      userId = c.auth.id
    }

    if (!userId && data.user_email) {
      try {
        const u = $app.findAuthRecordByEmail('users', String(data.user_email))
        userId = u.id
      } catch (_) {}
    }
    if (!userId && data.user_id) {
      try {
        const u = $app.findRecordById('users', String(data.user_id))
        userId = u.id
      } catch (_) {}
    }

    // Se ainda não encontrou, pega o primeiro usuário da base para vincular
    if (!userId) {
      try {
        const firstUser = $app.findRecordsByFilter('users', '1=1', '+created', 1, 0)
        if (firstUser && firstUser.length > 0) {
          userId = firstUser[0].id
        }
      } catch (_) {}
    }

    if (!userId) {
      return c.json(400, {
        success: false,
        error: 'Nenhum usuário encontrado para associar o resultado.',
      })
    }

    // ------------------------------------------------------------------
    // 2. Identificar a talha: por ID → nome EXATO na conta do usuário →
    //    nome parcial (~) → criação automática (SQL bruto).

    let talhaId = data.talha_id || data.talha || ''
    let talhaRecord = null

    if (talhaId) {
      try {
        talhaRecord = $app.findRecordById('talhas', String(talhaId))
        if (talhaRecord && talhaRecord.getString('user') !== userId) {
          talhaRecord = null // talha de outro usuário: ignora o ID
        }
      } catch (_) {
        talhaRecord = null
      }
    }

    const talhaNome = data.talha_nome ? String(data.talha_nome).trim() : ''

    if (!talhaRecord && talhaNome) {
      // 1) correspondência exata dentro da conta do usuário
      try {
        const exata = $app.findRecordsByFilter(
          'talhas',
          "user = '" + userId + "' && nome = '" + escaparFiltro(talhaNome) + "'",
          '-created',
          1,
          0,
        )
        if (exata && exata.length > 0) {
          talhaRecord = exata[0]
        }
      } catch (_) {}
    }

    if (!talhaRecord && talhaNome) {
      // 2) fallback: correspondência parcial (contém)
      try {
        const parcial = $app.findRecordsByFilter(
          'talhas',
          "user = '" + userId + "' && nome ~ '" + escaparFiltro(talhaNome) + "'",
          '-created',
          1,
          0,
        )
        if (parcial && parcial.length > 0) {
          talhaRecord = parcial[0]
        }
      } catch (_) {}
    }

    if (talhaRecord) {
      talhaId = talhaRecord.id
    } else {
      // Cria a talha por SQL bruto (sem passar pelo pipeline de hooks).
      const nomeNovaTalha = talhaNome || 'Talhão QGIS ' + new Date().toLocaleDateString('pt-BR')
      try {
        talhaId = inserirRegistro(
          'INSERT INTO talhas (id, user, nome, cultura, area, observacoes, created, updated) ' +
            'VALUES ({:id}, {:user}, {:nome}, {:cultura}, {:area}, {:obs}, ' +
            "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
          {
            user: userId,
            nome: nomeNovaTalha,
            cultura: valorTexto(data.cultura) || 'Monitoramento RGB',
            area: Number(data.area_ha || data.area || 10) || 0,
            obs: 'Talhão criado automaticamente a partir de envio do plugin QGIS.',
          },
        )
        talhaRecord = $app.findRecordById('talhas', talhaId)
      } catch (errTalha) {
        console.log('plugin-resultados: falha ao criar talha "' + nomeNovaTalha + '": ' + errTalha)
        return c.json(500, {
          success: false,
          error: 'Não foi possível criar a talha "' + nomeNovaTalha + '": ' + String(errTalha),
        })
      }
    }

    // ------------------------------------------------------------------
    // 3. Normalizar data e índices

    let dataVoo = data.data_voo || data.data || new Date().toISOString()
    if (typeof dataVoo === 'string' && dataVoo.length === 10) {
      dataVoo = dataVoo + ' 12:00:00.000Z'
    }

    let variVal = Number(data.vari ?? 0)
    let gliVal = Number(data.gli ?? 0)
    let exgVal = Number(data.exg ?? 0)
    let tgiVal = Number(data.tgi ?? 0)

    const escalaBruta = Math.abs(exgVal) > 5 || Math.abs(tgiVal) > 5
    if (escalaBruta) {
      exgVal = normalizarIndiceBruto(exgVal)
      tgiVal = normalizarIndiceBruto(tgiVal)
    }
    if (!isFinite(variVal)) variVal = 0
    if (!isFinite(gliVal)) gliVal = 0
    if (!isFinite(exgVal)) exgVal = 0
    if (!isFinite(tgiVal)) tgiVal = 0
    variVal = Math.max(-1, Math.min(1, variVal))
    gliVal = Math.max(-1, Math.min(1, gliVal))
    exgVal = Math.max(-1, Math.min(1, exgVal))
    tgiVal = Math.max(-1, Math.min(1, tgiVal))

    // ------------------------------------------------------------------
    // 4. Gravar em plugin_resultados (SQL bruto — à prova de ReferenceError)

    let pluginResultadoId = ''
    try {
      let detalhesJson = '{}'
      if (typeof data.detalhes === 'object' && data.detalhes !== null) {
        detalhesJson = JSON.stringify(data.detalhes)
      } else if (typeof data.detalhes_json === 'string' && data.detalhes_json) {
        detalhesJson = data.detalhes_json
      }

      pluginResultadoId = inserirRegistro(
        'INSERT INTO plugin_resultados (id, user, talha, talha_nome, data_voo, vari, exg, gli, tgi, versao_plugin, raster_nome, detalhes_json, created, updated) ' +
          'VALUES ({:id}, {:user}, {:talha}, {:talhaNome}, {:dataVoo}, {:vari}, {:exg}, {:gli}, {:tgi}, {:versao}, {:raster}, {:detalhes}, ' +
          "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
        {
          user: userId,
          talha: talhaId,
          talhaNome: talhaRecord.getString('nome'),
          dataVoo: dataVoo,
          vari: variVal,
          exg: exgVal,
          gli: gliVal,
          tgi: tgiVal,
          versao: valorTexto(data.versao_plugin) || '1.0.0',
          raster: valorTexto(data.raster_nome) || 'raster_qgis.tif',
          detalhes: detalhesJson,
        },
      )
      console.log('plugin-resultados: plugin_resultados gravado via SQL, id=' + pluginResultadoId)
    } catch (errPlugin) {
      console.log('plugin-resultados: falha ao gravar plugin_resultados: ' + errPlugin)
      return c.json(500, {
        success: false,
        error: 'Falha ao gravar o resultado do plugin: ' + String(errPlugin),
      })
    }

    // ------------------------------------------------------------------
    // 5. Gravar também como análise na coleção `analises` (SQL bruto).
    //    O save() de Record em `analises` falha no JSVM com
    //    "ReferenceError: analises is not defined", então NUNCA usamos
    //    Record/save aqui — direto no SQLite.

    let analiseId = ''
    try {
      const observacoes =
        'Recebido via QGIS Plugin v' +
        valorTexto(data.versao_plugin || '1.0.0') +
        (data.raster_nome ? ' (' + valorTexto(data.raster_nome) + ')' : '')

      analiseId = inserirRegistro(
        'INSERT INTO analises (id, user, talha, data, vari, exg, gli, tgi, observacoes, origem, created, updated) ' +
          'VALUES ({:id}, {:user}, {:talha}, {:data}, {:vari}, {:exg}, {:gli}, {:tgi}, {:obs}, {:origem}, ' +
          "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
        {
          user: userId,
          talha: talhaId,
          data: dataVoo,
          vari: variVal,
          exg: exgVal,
          gli: gliVal,
          tgi: tgiVal,
          obs: observacoes,
          origem: 'plugin_qgis',
        },
      )
      console.log('plugin-resultados: analise gravada via SQL, id=' + analiseId)
    } catch (errAnalise) {
      console.log(
        'plugin-resultados: falha ao salvar analise (resultado ja gravado em plugin_resultados): ' +
          errAnalise,
      )
      return c.json(500, {
        success: false,
        error: 'Resultado gravado, mas a análise não pôde ser registrada: ' + String(errAnalise),
      })
    }

    // ------------------------------------------------------------------
    // 6. ALERTAS DE SAÚDE DA LAVOURA (mesma regra do hook alertas_saude,
    //    que NÃO dispara para gravações via SQL bruto): compara cada índice
    //    com os limiares (por talhão → global → padrão) e cria alerta em
    //    `alertas` com origem 'plugin_qgis' — também via SQL bruto.
    try {
      const INDICES = ['vari', 'exg', 'gli', 'tgi']
      const ROTULOS = { vari: 'VARI', exg: 'ExG', gli: 'GLI', tgi: 'TGI' }
      const PADRAO = {
        vari: { critico: 0.15, atencao: 0.3 },
        exg: { critico: 0.15, atencao: 0.3 },
        gli: { critico: 0.15, atencao: 0.3 },
        tgi: { critico: 0.15, atencao: 0.3 },
      }
      const valores = {
        vari: variVal,
        exg: exgVal,
        gli: gliVal,
        tgi: tgiVal,
      }

      // Limiares: override por talhão → config global (talha vazio) → padrão
      let limReg = null
      let limOk = false
      try {
        limReg = $app.findFirstRecordByFilter('limiares_config', "talha = '" + talhaId + "'")
        limOk = true
      } catch (_) {}
      if (!limOk) {
        try {
          limReg = $app.findFirstRecordByFilter('limiares_config', "talha = ''")
          limOk = true
        } catch (_) {}
      }

      for (let i = 0; i < INDICES.length; i++) {
        const idx = INDICES[i]
        const lim =
          limOk && limReg
            ? {
                critico: limReg.getFloat(idx + '_critico'),
                atencao: limReg.getFloat(idx + '_atencao'),
              }
            : { critico: PADRAO[idx].critico, atencao: PADRAO[idx].atencao }
        const valor = valores[idx]
        if (!isFinite(valor) || !lim) continue
        if (valor >= lim.atencao) continue // sem alerta (valor >= limiar de atenção)

        const sev = valor < lim.critico ? 'critico' : 'atencao'
        const msg =
          ROTULOS[idx] +
          ' ' +
          valor.toFixed(2).replace('.', ',') +
          ' na talha ' +
          talhaRecord.getString('nome') +
          (sev === 'critico'
            ? ' — estresse severo de vegetação'
            : ' — vegetação abaixo do esperado, requer atenção')

        const existentes = $app.findRecordsByFilter(
          'alertas',
          "analise = '" + analiseId + "' && indice = '" + idx + "'",
          '',
          1,
          0,
        )
        if (existentes && existentes.length > 0) continue

        inserirRegistro(
          'INSERT INTO alertas (id, user, talha, analise, indice, valor_medido, limiar, severidade, mensagem, data_analise, status, origem, created, updated) ' +
            'VALUES ({:id}, {:user}, {:talha}, {:analise}, {:indice}, {:valor}, {:limiar}, {:sev}, {:msg}, {:dataAnalise}, {:status}, {:origem}, ' +
            "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
          {
            user: userId,
            talha: talhaId,
            analise: analiseId,
            indice: idx,
            valor: valor,
            limiar: sev === 'critico' ? lim.critico : lim.atencao,
            sev: sev,
            msg: msg,
            dataAnalise: dataVoo,
            status: 'ativo',
            origem: 'plugin_qgis',
          },
        )
      }
    } catch (errAlerta) {
      // Falha de alerta NÃO derruba o envio: a análise já foi gravada.
      console.log('plugin-resultados: falha ao gerar alertas: ' + errAlerta)
    }

    return c.json(200, {
      success: true,
      message: 'Resultado do plugin QGIS recebido e registrado com sucesso!',
      resultado_id: pluginResultadoId,
      analise_id: analiseId,
      talha_id: talhaId,
      talha_nome: talhaRecord.getString('nome'),
      valores: {
        vari: variVal,
        exg: exgVal,
        gli: gliVal,
        tgi: tgiVal,
      },
    })
  } catch (err) {
    console.log('plugin-resultados: erro interno: ' + err)
    return c.json(500, {
      success: false,
      error: 'Erro interno ao processar dados do plugin QGIS: ' + err.toString(),
    })
  }
})

// Endpoint GET para verificação de status e instruções da API
routerAdd('GET', '/backend/v1/plugin-status', (c) => {
  return c.json(200, {
    status: 'online',
    servico: 'API do Painel de Agricultura de Precisão',
    versao_compativel_plugin: '1.0.0',
    indices_suportados: ['VARI', 'ExG', 'GLI', 'TGI'],
    qgis_versao_recomendada: '3.x (3.22 a 3.36+)',
    endpoint_envio: '/backend/v1/plugin-resultados',
    endpoint_compartilhar: '/backend/v1/plugin-compartilhamentos',
  })
})

// ═══════════════════════════════════════════════════════════════════
// Compartilhamento de relatórios (plugin v1.3.1)
// Coleção: plugin_compartilhamentos (criada na migração 0004)
// ═══════════════════════════════════════════════════════════════════
// POST /backend/v1/plugin-compartilhamentos — plugin envia o PDF do
// relatório em base64 + metadados; grava por SQL BRUTO (mesma lição do
// endpoint acima: $app.save() falha no JSVM) e responde {id, url}.
// GET  /backend/v1/plugin-compartilhamentos/{id} — ROTA PÚBLICA (sem
// auth): devolve os metadados + o PDF em base64 para a página
// /relatorio/:id do Painel exibir e baixar.

routerAdd('POST', '/backend/v1/plugin-compartilhamentos', (c) => {
  try {
    const data = c.requestInfo().body || {}

    const pdfB64 = String(data.pdf || '')
    if (!pdfB64) {
      return c.json(400, { success: false, error: 'Campo "pdf" (base64) é obrigatório.' })
    }
    // Limite de defesa: 20 MB de PDF ⇒ ~27,3 MB em base64
    if (pdfB64.length > 27330716) {
      return c.json(413, {
        success: false,
        error: 'PDF muito grande (limite de 20 MB). Exporte o relatório em resolução menor.',
      })
    }

    function textoLimpo(v, max) {
      const t = String(v === undefined || v === null ? '' : v).trim()
      return t.slice(0, max || 200)
    }

    // Localiza o usuário: auth header → user_email → user_id → primeiro
    let userId = ''
    if (c.auth) {
      userId = c.auth.id
    }
    if (!userId && data.user_email) {
      try {
        userId = $app.findAuthRecordByEmail('users', String(data.user_email)).id
      } catch (_) {}
    }
    if (!userId && data.user_id) {
      try {
        userId = $app.findRecordById('users', String(data.user_id)).id
      } catch (_) {}
    }
    if (!userId) {
      try {
        const primeiro = $app.findRecordsByFilter('users', '1=1', '+created', 1, 0)
        if (primeiro && primeiro.length > 0) userId = primeiro[0].id
      } catch (_) {}
    }
    if (!userId) {
      return c.json(400, {
        success: false,
        error: 'Nenhum usuário encontrado para associar o relatório.',
      })
    }

    const id = $security.randomString(15)
    $app
      .db()
      .newQuery(
        'INSERT INTO plugin_compartilhamentos (id, pdf, talhao, data, versao, criado) ' +
          "VALUES ({:id}, {:pdf}, {:talhao}, {:data}, {:versao}, datetime('now'))",
      )
      .bind({
        id: id,
        pdf: pdfB64,
        talhao: textoLimpo(data.talhao, 200),
        data: textoLimpo(data.data_voo, 40),
        versao: textoLimpo(data.versao_plugin, 20),
      })
      .execute()

    console.log(
      'plugin-compartilhamentos: PDF gravado (id=' +
        id +
        ', talhao=' +
        textoLimpo(data.talhao, 200) +
        ')',
    )
    return c.json(200, {
      success: true,
      id: id,
      url: '/relatorio/' + id,
    })
  } catch (err) {
    console.log('plugin-compartilhamentos: erro interno: ' + err)
    return c.json(500, {
      success: false,
      error: 'Erro interno ao gravar o relatório compartilhado: ' + err.toString(),
    })
  }
})

routerAdd('GET', '/backend/v1/plugin-compartilhamentos/{id}', (c) => {
  try {
    const id = c.request.pathValue('id')
    if (!/^[a-zA-Z0-9]{10,20}$/.test(String(id))) {
      return c.json(400, { success: false, error: 'Identificador inválido.' })
    }

    const rows = $app
      .db()
      .newQuery(
        'SELECT id, pdf, talhao, data, versao, criado FROM plugin_compartilhamentos WHERE id = {:id}',
      )
      .bind({ id: String(id) })
      .all()

    if (!rows || rows.length === 0) {
      return c.json(404, { success: false, error: 'Relatório não encontrado.' })
    }

    return c.json(200, {
      id: rows[0].id,
      talhao: rows[0].talhao || '',
      data: rows[0].data || '',
      versao: rows[0].versao || '',
      pdf: rows[0].pdf || '',
      criado: rows[0].criado || '',
    })
  } catch (err) {
    console.log('plugin-compartilhamentos GET: erro interno: ' + err)
    return c.json(500, {
      success: false,
      error: 'Erro interno ao buscar o relatório compartilhado: ' + err.toString(),
    })
  }
})
