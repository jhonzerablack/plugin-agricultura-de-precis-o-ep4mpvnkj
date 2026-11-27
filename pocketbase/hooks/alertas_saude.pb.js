// Hook: geração automática de ALERTAS DE SAÚDE DA LAVOURA
// - Dispara sempre que uma nova análise é criada (via web OU via plugin QGIS,
//   pois o endpoint do plugin grava também um registro em `analises`).
// - Compara os índices VARI/ExG/GLI/TGI com os limiares configurados
//   (override por talhão -> global -> padrão embutido).
// - Evita duplicidade via verificação explícita (analise + indice).
// - Quando os limiares são criados/alterados, reavalia as análises existentes:
//   cria alertas novos que passaram a valer e remove alertas ativos que não se
//   aplicam mais (alertas já resolvidos pelo usuário são preservados).
//
// ═══════════════════════════════════════════════════════════════════
// LIÇÕES DO JSVM DO POCKETBASE (não regridir):
// 1. A assinatura dos hooks onRecord* é (handler, ...tags). Passar a tag
//    como primeiro argumento — ex. onRecordAfterCreateSuccess('analises')
//    — faz o JSVM executar a STRING como se fosse o handler depois do
//    INSERT: a linha é gravada, mas o cliente recebe 400
//    "Failed to create record." (ReferenceError na tag executada).
// 2. Callbacks rodam em VMs isoladas: nada de lógica top-level.
// 3. ESCRITA de alertas via SQL BRUTO ($app.db().newQuery) — mesmo padrão
//    à prova de ReferenceError do endpoint plugin_endpoints.pb.js.
//    Leituras usam findRecordsByFilter/findRecordById (seguras).
// ═══════════════════════════════════════════════════════════════════

// 1. Nova análise criada (web ou plugin): avalia limiares e gera alertas
onRecordAfterCreateSuccess(function (e) {
  try {
    var INDICES = ['vari', 'exg', 'gli', 'tgi']
    var ROTULOS = { vari: 'VARI', exg: 'ExG', gli: 'GLI', tgi: 'TGI' }
    var PADRAO = {
      vari: { critico: 0.15, atencao: 0.3 },
      exg: { critico: 0.15, atencao: 0.3 },
      gli: { critico: 0.15, atencao: 0.3 },
      tgi: { critico: 0.15, atencao: 0.3 },
    }

    function carregarLimiares(talhaId) {
      var out = {}
      var encontrado = false
      var registro = null
      var filtros = []
      if (talhaId) filtros.push("talha = '" + talhaId + "'")
      filtros.push("talha = ''")
      for (var f = 0; f < filtros.length; f++) {
        try {
          registro = $app.findFirstRecordByFilter('limiares_config', filtros[f])
          encontrado = true
          break
        } catch (_) {}
      }
      for (var i = 0; i < INDICES.length; i++) {
        var idx = INDICES[i]
        if (encontrado && registro) {
          out[idx] = {
            critico: registro.getFloat(idx + '_critico'),
            atencao: registro.getFloat(idx + '_atencao'),
          }
        } else {
          out[idx] = { critico: PADRAO[idx].critico, atencao: PADRAO[idx].atencao }
        }
      }
      return out
    }

    function severidadePara(valor, lim) {
      if (!lim || !isFinite(valor)) return ''
      if (valor < lim.critico) return 'critico'
      if (valor < lim.atencao) return 'atencao'
      return ''
    }

    function existeAlerta(analiseId, idx) {
      var found = $app.findRecordsByFilter(
        'alertas',
        "analise = '" + analiseId + "' && indice = '" + idx + "'",
        '',
        1,
        0,
      )
      return found && found.length > 0
    }

    var analise = e.record
    var talhaId = analise.getString('talha')
    if (talhaId) {
      var talhaNome = ''
      try {
        talhaNome = $app.findRecordById('talhas', talhaId).getString('nome')
      } catch (_) {
        talhaNome = ''
      }

      if (talhaNome) {
        var limiares = carregarLimiares(talhaId)
        var dataAnalise = analise.getString('data')
        var origem = analise.getString('origem') || 'web'

        for (var i = 0; i < INDICES.length; i++) {
          var idx = INDICES[i]
          var valor = Number(analise.getString(idx))
          var lim = limiares[idx]
          var sev = severidadePara(valor, lim)
          if (!sev) continue
          if (existeAlerta(analise.id, idx)) continue

          var msg =
            ROTULOS[idx] +
            ' ' +
            valor.toFixed(2).replace('.', ',') +
            ' na talha ' +
            talhaNome +
            (sev === 'critico'
              ? ' — estresse severo de vegetação'
              : ' — vegetação abaixo do esperado, requer atenção')

          $app
            .db()
            .newQuery(
              'INSERT INTO alertas (id, user, talha, analise, indice, valor_medido, limiar, severidade, mensagem, data_analise, status, origem, created, updated) ' +
                'VALUES ({:id}, {:user}, {:talha}, {:analise}, {:indice}, {:valor}, {:limiar}, {:sev}, {:msg}, {:dataAnalise}, {:status}, {:origem}, ' +
                "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
            )
            .bind({
              id: $security.randomString(15),
              user: analise.getString('user'),
              talha: talhaId,
              analise: analise.id,
              indice: idx,
              valor: valor,
              limiar: sev === 'critico' ? lim.critico : lim.atencao,
              sev: sev,
              msg: msg,
              dataAnalise: dataAnalise,
              status: 'ativo',
              origem: origem,
            })
            .execute()
        }
      }
    }
  } catch (err) {
    // Falha de alerta NÃO derruba a criação da análise.
    console.log('alertas: falha ao gerar alertas p/ analise ' + e.record.id + ': ' + err)
  }
  e.next()
}, 'analises')

// 2/3. Mudança de limiares (global ou por talhão) reavalia os alertas existentes
function reavaliarAposLimiares(e) {
  try {
    var INDICES = ['vari', 'exg', 'gli', 'tgi']
    var ROTULOS = { vari: 'VARI', exg: 'ExG', gli: 'GLI', tgi: 'TGI' }
    var PADRAO = {
      vari: { critico: 0.15, atencao: 0.3 },
      exg: { critico: 0.15, atencao: 0.3 },
      gli: { critico: 0.15, atencao: 0.3 },
      tgi: { critico: 0.15, atencao: 0.3 },
    }

    function carregarLimiares(talhaId) {
      var out = {}
      var encontrado = false
      var registro = null
      var filtros = []
      if (talhaId) filtros.push("talha = '" + talhaId + "'")
      filtros.push("talha = ''")
      for (var f = 0; f < filtros.length; f++) {
        try {
          registro = $app.findFirstRecordByFilter('limiares_config', filtros[f])
          encontrado = true
          break
        } catch (_) {}
      }
      for (var i = 0; i < INDICES.length; i++) {
        var idx = INDICES[i]
        if (encontrado && registro) {
          out[idx] = {
            critico: registro.getFloat(idx + '_critico'),
            atencao: registro.getFloat(idx + '_atencao'),
          }
        } else {
          out[idx] = { critico: PADRAO[idx].critico, atencao: PADRAO[idx].atencao }
        }
      }
      return out
    }

    function severidadePara(valor, lim) {
      if (!lim || !isFinite(valor)) return ''
      if (valor < lim.critico) return 'critico'
      if (valor < lim.atencao) return 'atencao'
      return ''
    }

    function existeAlerta(analiseId, idx) {
      var found = $app.findRecordsByFilter(
        'alertas',
        "analise = '" + analiseId + "' && indice = '" + idx + "'",
        '',
        1,
        0,
      )
      return found && found.length > 0 ? found[0] : null
    }

    var talhaId = e.record.getString('talha')
    var filtro = talhaId ? "talha = '" + talhaId + "'" : '1=1'
    var analises = $app.findRecordsByFilter('analises', filtro, '-created', 500, 0)

    for (var i = 0; i < analises.length; i++) {
      var analise = analises[i]
      var aTalhaId = analise.getString('talha')
      if (!aTalhaId) continue

      var talhaNome = ''
      try {
        talhaNome = $app.findRecordById('talhas', aTalhaId).getString('nome')
      } catch (_) {
        continue
      }

      var limiares = carregarLimiares(aTalhaId)
      var dataAnalise = analise.getString('data')
      var origem = analise.getString('origem') || 'web'

      for (var j = 0; j < INDICES.length; j++) {
        var idx2 = INDICES[j]
        var valor2 = Number(analise.getString(idx2))
        var lim2 = limiares[idx2]
        var sev2 = severidadePara(valor2, lim2)

        if (sev2) {
          if (existeAlerta(analise.id, idx2)) continue

          var msg =
            ROTULOS[idx2] +
            ' ' +
            valor2.toFixed(2).replace('.', ',') +
            ' na talha ' +
            talhaNome +
            (sev2 === 'critico'
              ? ' — estresse severo de vegetação'
              : ' — vegetação abaixo do esperado, requer atenção')

          $app
            .db()
            .newQuery(
              'INSERT INTO alertas (id, user, talha, analise, indice, valor_medido, limiar, severidade, mensagem, data_analise, status, origem, created, updated) ' +
                'VALUES ({:id}, {:user}, {:talha}, {:analise}, {:indice}, {:valor}, {:limiar}, {:sev}, {:msg}, {:dataAnalise}, {:status}, {:origem}, ' +
                "strftime('%Y-%m-%d %H:%M:%S','now'), strftime('%Y-%m-%d %H:%M:%S','now'))",
            )
            .bind({
              id: $security.randomString(15),
              user: analise.getString('user'),
              talha: aTalhaId,
              analise: analise.id,
              indice: idx2,
              valor: valor2,
              limiar: sev2 === 'critico' ? lim2.critico : lim2.atencao,
              sev: sev2,
              msg: msg,
              dataAnalise: dataAnalise,
              status: 'ativo',
              origem: origem,
            })
            .execute()
        } else {
          // Índice não está mais em faixa ruim: remove alerta ATIVO que não se aplica mais
          var existente = existeAlerta(analise.id, idx2)
          if (existente && existente.getString('status') === 'ativo') {
            $app
              .db()
              .newQuery('DELETE FROM alertas WHERE id = {:id}')
              .bind({ id: existente.id })
              .execute()
          }
        }
      }
    }
  } catch (err) {
    console.log('alertas: falha ao reavaliar após alterar limiares: ' + err)
  }
  e.next()
}

onRecordAfterCreateSuccess(reavaliarAposLimiares, 'limiares_config')
onRecordAfterUpdateSuccess(reavaliarAposLimiares, 'limiares_config')
