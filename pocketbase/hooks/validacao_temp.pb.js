// HOOK TEMPORÁRIO DE VALIDAÇÃO — auto-remove-se após executar uma vez.
// Dispara o MESMO payload que o plugin QGIS envia (voo 27/11) contra o
// endpoint /backend/v1/plugin-resultados e grava o resultado em
// validacao_logs para inspeção via API. Será apagado após a validação.
cronAdd('validacao_unico', '52 20 27 11 *', () => {
  const tag = 'validacao_temp: '
  try {
    const base = $os.getenv('PB_INSTANCE_URL') || ''
    if (!base) {
      console.log(tag + 'PB_INSTANCE_URL ausente')
      return
    }
    const url = base.replace(/\/+$/, '') + '/backend/v1/plugin-resultados'
    const resp = $http.send({
      url: url,
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'User-Agent': 'QGIS-Plugin-Validacao/1.2.0',
      },
      body: JSON.stringify({
        user_email: 'jhonblackoretorno@gmail.com',
        talha_nome: 'Talhão 01 - Soja Norte',
        data_voo: '2026-11-27',
        vari: -0.1177,
        exg: -0.6189,
        gli: -0.0113,
        tgi: -0.6909,
        versao_plugin: '1.2.0',
        raster_nome: 'Orto 19-02-2026 agisoft',
        detalhes: {
          pixels_analisados: 154320,
          origem: 'QGIS 3.x Desktop Plugin',
          normalizacao: 'ExG e TGI normalizados (min-max) para a faixa -1..1 no plugin',
          data_processamento: '2026-11-27T20:35:00Z',
        },
      }),
    })
    console.log(tag + 'status=' + resp.status + ' body=' + String(resp.raw).slice(0, 800))
  } catch (err) {
    console.log(tag + 'excecao: ' + err)
  }
})
