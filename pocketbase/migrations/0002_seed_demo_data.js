migrate(
  (app) => {
    const users = app.findCollectionByNameOrId('_pb_users_auth_')
    const email = 'jhonblackoretorno@gmail.com'

    let adminUser
    try {
      adminUser = app.findAuthRecordByEmail('_pb_users_auth_', email)
    } catch (_) {
      adminUser = new Record(users)
      adminUser.setEmail(email)
      adminUser.setPassword('Skip@Pass')
      adminUser.setVerified(true)
      adminUser.set('name', 'Produtor Rural')
      app.save(adminUser)
    }

    const talhasCol = app.findCollectionByNameOrId('talhas')
    const analisesCol = app.findCollectionByNameOrId('analises')
    const pluginResCol = app.findCollectionByNameOrId('plugin_resultados')

    // Idempotente: só cria dados de demonstração se não houver talhas para este usuário
    const existingTalhas = app.findRecordsByFilter(
      'talhas',
      "user = '" + adminUser.id + "'",
      '-created',
      1,
      0,
    )

    if (existingTalhas && existingTalhas.length > 0) {
      return
    }

    // Talha 1: Soja - Talhão Norte
    const t1 = new Record(talhasCol)
    t1.set('user', adminUser.id)
    t1.set('nome', 'Talhão 01 - Soja Norte')
    t1.set('cultura', 'Soja Intacta')
    t1.set('area', 48.5)
    t1.set(
      'observacoes',
      'Solo argiloso, semeadura realizada no início de outubro. Irrigação por pivô central.',
    )
    app.save(t1)

    // Talha 2: Milho - Talhão Sul
    const t2 = new Record(talhasCol)
    t2.set('user', adminUser.id)
    t2.set('nome', 'Talhão 02 - Milho Safrinha')
    t2.set('cultura', 'Milho')
    t2.set('area', 32.0)
    t2.set(
      'observacoes',
      'Área com histórico de manchas de nematoide. Monitoramento RGB frequente por drone.',
    )
    app.save(t2)

    // Talha 3: Algodão - Talhão Oeste
    const t3 = new Record(talhasCol)
    t3.set('user', adminUser.id)
    t3.set('nome', 'Talhão 03 - Algodoeiro Oeste')
    t3.set('cultura', 'Algodão')
    t3.set('area', 65.2)
    t3.set('observacoes', 'Monitoramento de dessecação e vigor vegetativo pós-chuvas.')
    app.save(t3)

    // Análises para Talhão 01
    const a1 = new Record(analisesCol)
    a1.set('user', adminUser.id)
    a1.set('talha', t1.id)
    a1.set('data', '2025-02-10 10:30:00.000Z')
    a1.set('vari', 0.38)
    a1.set('exg', 42.1)
    a1.set('gli', 0.28)
    a1.set('tgi', 18.4)
    a1.set(
      'observacoes',
      'Voo com DJI Mavic 3 Enterprise RGB a 80m de altura. Excelente vigor foliar.',
    )
    a1.set('origem', 'web')
    app.save(a1)

    const a2 = new Record(analisesCol)
    a2.set('user', adminUser.id)
    a2.set('talha', t1.id)
    a2.set('data', '2025-02-24 11:15:00.000Z')
    a2.set('vari', 0.44)
    a2.set('exg', 48.6)
    a2.set('gli', 0.33)
    a2.set('tgi', 21.2)
    a2.set('observacoes', 'Voo de acompanhamento. Crescimento uniforme do dossel vegetativo.')
    a2.set('origem', 'web')
    app.save(a2)

    // Análise para Talhão 02
    const a3 = new Record(analisesCol)
    a3.set('user', adminUser.id)
    a3.set('talha', t2.id)
    a3.set('data', '2025-02-18 14:00:00.000Z')
    a3.set('vari', 0.29)
    a3.set('exg', 31.8)
    a3.set('gli', 0.22)
    a3.set('tgi', 14.5)
    a3.set('observacoes', 'Aparecimento de leve estresse hídrico no quadrante sudoeste.')
    a3.set('origem', 'web')
    app.save(a3)

    // Resultado enviado pelo Plugin QGIS para Talhão 01
    const p1 = new Record(pluginResCol)
    p1.set('user', adminUser.id)
    p1.set('talha', t1.id)
    p1.set('talha_nome', 'Talhão 01 - Soja Norte')
    p1.set('data_voo', '2025-02-27 09:45:00.000Z')
    p1.set('vari', 0.46)
    p1.set('exg', 51.2)
    p1.set('gli', 0.35)
    p1.set('tgi', 22.8)
    p1.set('versao_plugin', '1.0.0')
    p1.set('raster_nome', 'ortomosaico_rgb_talhao01_20250227.tif')
    p1.set(
      'detalhes_json',
      JSON.stringify({
        resolucao_cm_px: 3.2,
        area_processada_ha: 48.5,
        qgis_versao: '3.34.4-Prizren',
        tempo_processamento_s: 14.2,
      }),
    )
    app.save(p1)

    // Resultado enviado pelo Plugin QGIS para Talhão 02
    const p2 = new Record(pluginResCol)
    p2.set('user', adminUser.id)
    p2.set('talha', t2.id)
    p2.set('talha_nome', 'Talhão 02 - Milho Safrinha')
    p2.set('data_voo', '2025-03-01 15:20:00.000Z')
    p2.set('vari', 0.32)
    p2.set('exg', 35.4)
    p2.set('gli', 0.24)
    p2.set('tgi', 16.1)
    p2.set('versao_plugin', '1.0.0')
    p2.set('raster_nome', 'milho_safrinha_orto_mar2025.tif')
    p2.set(
      'detalhes_json',
      JSON.stringify({
        resolucao_cm_px: 4.1,
        area_processada_ha: 32.0,
        qgis_versao: '3.28.15-Firenze',
        tempo_processamento_s: 9.8,
      }),
    )
    app.save(p2)
  },
  (app) => {
    // down
  },
)
