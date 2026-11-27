// Endpoint TEMPORÁRIO de diagnóstico: prova que o pipeline de criação em
// `analises` (INSERT + hooks pós-criação + geração de alertas) funciona.
// Cria um registro de teste, conta os alertas gerados, e APAGA tudo ao final.
routerAdd('GET', '/backend/v1/diag-analise', function (c) {
  var resultado = {}
  var rec = null
  try {
    var talha = $app.findFirstRecordByFilter('talhas', '1=1')
    var col = $app.findCollectionByNameOrId('analises')
    rec = new Record(col)
    rec.set('user', talha.getString('user'))
    rec.set('talha', talha.id)
    rec.set('data', '2026-11-27 12:00:00.000Z')
    rec.set('vari', -0.154)
    rec.set('exg', -0.465)
    rec.set('gli', -0.0058)
    rec.set('tgi', -0.515)
    rec.set('origem', 'web')
    rec.set('observacoes', 'registro de diagnóstico — apagado ao final')
    $app.save(rec)

    resultado.saved = true
    resultado.id = rec.id

    var alertas = $app.findRecordsByFilter('alertas', "analise = '" + rec.id + "'", '', 10, 0)
    resultado.alertasGerados = alertas.length
    var resumo = []
    for (var i = 0; i < alertas.length; i++) {
      resumo.push(alertas[i].getString('indice') + ':' + alertas[i].getString('severidade'))
    }
    resultado.alertas = resumo
  } catch (err) {
    resultado.saved = false
    resultado.erro = String(err)
  }
  // limpeza: apaga alertas e a análise de teste
  try {
    if (rec && rec.id) {
      $app.db().newQuery('DELETE FROM alertas WHERE analise = {:id}').bind({ id: rec.id }).execute()
      $app.delete(rec)
    }
  } catch (err2) {
    resultado.erroLimpeza = String(err2)
  }
  return c.json(200, resultado)
})
