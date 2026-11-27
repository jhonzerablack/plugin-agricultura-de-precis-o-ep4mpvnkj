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
// IMPORTANTE (JSVM do PocketBase): callbacks (onRecord*, routerAdd) rodam em
// um pool de VMs separado — declarações top-level NÃO são visíveis dentro
// deles e causam "ReferenceError: X is not defined". Por isso TODA a lógica
// (constantes e funções auxiliares) vive DENTRO de cada callback.

// Geração no ato de salvar a análise (web) e de receber resultado do plugin
onRecordAfterCreateSuccess('analises').bind(function (e) {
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
      // 1) Override por talhão; 2) config global (talha vazio)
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

          var col = $app.findCollectionByNameOrId('alertas')
          var alerta = new Record(col)
          alerta.set('user', analise.getString('user'))
          alerta.set('talha', talhaId)
          alerta.set('analise', analise.id)
          alerta.set('indice', idx)
          alerta.set('valor_medido', valor)
          alerta.set('limiar', sev === 'critico' ? lim.critico : lim.atencao)
          alerta.set('severidade', sev)
          alerta.set('mensagem', msg)
          alerta.set('data_analise', dataAnalise)
          alerta.set('status', 'ativo')
          alerta.set('origem', origem)
          $app.save(alerta)
        }
      }
    }
  } catch (err) {
    console.log('alertas: falha ao gerar alertas p/ analise ' + e.record.id + ': ' + err)
  }
  e.next()
})

// Mudança de limiares (global ou por talhão) reavalia os alertas existentes
onRecordAfterCreateSuccess('limiares_config').bind(function (e) {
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

    function gerarAlertasParaAnalise(analise) {
      var talhaId = analise.getString('talha')
      if (!talhaId) return

      var talhaNome = ''
      try {
        talhaNome = $app.findRecordById('talhas', talhaId).getString('nome')
      } catch (_) {
        return
      }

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

        var col = $app.findCollectionByNameOrId('alertas')
        var alerta = new Record(col)
        alerta.set('user', analise.getString('user'))
        alerta.set('talha', talhaId)
        alerta.set('analise', analise.id)
        alerta.set('indice', idx)
        alerta.set('valor_medido', valor)
        alerta.set('limiar', sev === 'critico' ? lim.critico : lim.atencao)
        alerta.set('severidade', sev)
        alerta.set('mensagem', msg)
        alerta.set('data_analise', dataAnalise)
        alerta.set('status', 'ativo')
        alerta.set('origem', origem)
        $app.save(alerta)
      }
    }

    var talhaId = e.record.getString('talha')
    var filtro = talhaId ? "talha = '" + talhaId + "'" : '1=1'
    var analises = $app.findRecordsByFilter('analises', filtro, '-created', 500, 0)

    for (var i = 0; i < analises.length; i++) {
      var analise = analises[i]
      var limiares = carregarLimiares(analise.getString('talha'))
      gerarAlertasParaAnalise(analise)

      for (var j = 0; j < INDICES.length; j++) {
        var idx2 = INDICES[j]
        var valor2 = Number(analise.getString(idx2))
        var sev2 = severidadePara(valor2, limiares[idx2])
        if (sev2) continue

        // Índice não está mais em faixa ruim: remove alerta ATIVO que não se aplica mais
        var existente = existeAlerta(analise.id, idx2)
        if (existente && existente.getString('status') === 'ativo') {
          $app.delete(existente)
        }
      }
    }
  } catch (err) {
    console.log('alertas: falha ao reavaliar após criar limiares: ' + err)
  }
  e.next()
})

onRecordAfterUpdateSuccess('limiares_config').bind(function (e) {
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

    function gerarAlertasParaAnalise(analise) {
      var talhaId = analise.getString('talha')
      if (!talhaId) return

      var talhaNome = ''
      try {
        talhaNome = $app.findRecordById('talhas', talhaId).getString('nome')
      } catch (_) {
        return
      }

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

        var col = $app.findCollectionByNameOrId('alertas')
        var alerta = new Record(col)
        alerta.set('user', analise.getString('user'))
        alerta.set('talha', talhaId)
        alerta.set('analise', analise.id)
        alerta.set('indice', idx)
        alerta.set('valor_medido', valor)
        alerta.set('limiar', sev === 'critico' ? lim.critico : lim.atencao)
        alerta.set('severidade', sev)
        alerta.set('mensagem', msg)
        alerta.set('data_analise', dataAnalise)
        alerta.set('status', 'ativo')
        alerta.set('origem', origem)
        $app.save(alerta)
      }
    }

    var talhaId = e.record.getString('talha')
    var filtro = talhaId ? "talha = '" + talhaId + "'" : '1=1'
    var analises = $app.findRecordsByFilter('analises', filtro, '-created', 500, 0)

    for (var i = 0; i < analises.length; i++) {
      var analise = analises[i]
      var limiares = carregarLimiares(analise.getString('talha'))
      gerarAlertasParaAnalise(analise)

      for (var j = 0; j < INDICES.length; j++) {
        var idx2 = INDICES[j]
        var valor2 = Number(analise.getString(idx2))
        var sev2 = severidadePara(valor2, limiares[idx2])
        if (sev2) continue

        // Índice não está mais em faixa ruim: remove alerta ATIVO que não se aplica mais
        var existente = existeAlerta(analise.id, idx2)
        if (existente && existente.getString('status') === 'ativo') {
          $app.delete(existente)
        }
      }
    }
  } catch (err) {
    console.log('alertas: falha ao reavaliar após atualizar limiares: ' + err)
  }
  e.next()
})
