migrate(
  (app) => {
    const usersCollection = app.findCollectionByNameOrId('_pb_users_auth_')

    // 1. Talhas (talhões agrícolas)
    const talhas = new Collection({
      name: 'talhas',
      type: 'base',
      listRule: "@request.auth.id != '' && user = @request.auth.id",
      viewRule: "@request.auth.id != '' && user = @request.auth.id",
      createRule: "@request.auth.id != ''",
      updateRule: "@request.auth.id != '' && user = @request.auth.id",
      deleteRule: "@request.auth.id != '' && user = @request.auth.id",
      fields: [
        {
          name: 'user',
          type: 'relation',
          required: true,
          collectionId: usersCollection.id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        { name: 'nome', type: 'text', required: true },
        { name: 'cultura', type: 'text', required: true },
        { name: 'area', type: 'number', required: false, min: 0 },
        { name: 'observacoes', type: 'text' },
        { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
      ],
      indexes: [
        'CREATE INDEX idx_talhas_user ON talhas (user)',
        'CREATE INDEX idx_talhas_nome ON talhas (nome)',
      ],
    })
    app.save(talhas)

    // 2. Analises (análises feitas via web ou registradas)
    const analises = new Collection({
      name: 'analises',
      type: 'base',
      listRule: "@request.auth.id != '' && user = @request.auth.id",
      viewRule: "@request.auth.id != '' && user = @request.auth.id",
      createRule: "@request.auth.id != ''",
      updateRule: "@request.auth.id != '' && user = @request.auth.id",
      deleteRule: "@request.auth.id != '' && user = @request.auth.id",
      fields: [
        {
          name: 'user',
          type: 'relation',
          required: true,
          collectionId: usersCollection.id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'talha',
          type: 'relation',
          required: true,
          collectionId: talhas.id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        { name: 'data', type: 'date', required: true },
        { name: 'vari', type: 'number', required: true },
        { name: 'exg', type: 'number', required: true },
        { name: 'gli', type: 'number', required: true },
        { name: 'tgi', type: 'number', required: true },
        {
          name: 'imagem',
          type: 'file',
          maxSelect: 1,
          maxSize: 20971520,
          mimeTypes: ['image/jpeg', 'image/png', 'image/webp', 'image/tiff'],
        },
        { name: 'observacoes', type: 'text' },
        { name: 'origem', type: 'text' }, // "web" ou "plugin_qgis"
        { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
      ],
      indexes: [
        'CREATE INDEX idx_analises_user_talha ON analises (user, talha)',
        'CREATE INDEX idx_analises_data ON analises (data DESC)',
      ],
    })
    app.save(analises)

    // 3. Resultados enviados pelo plugin QGIS
    const pluginResultados = new Collection({
      name: 'plugin_resultados',
      type: 'base',
      // Leitura: usuário logado dono do talhão ou dono do registro
      listRule: "@request.auth.id != '' && user = @request.auth.id",
      viewRule: "@request.auth.id != '' && user = @request.auth.id",
      createRule: "@request.auth.id != ''",
      updateRule: "@request.auth.id != '' && user = @request.auth.id",
      deleteRule: "@request.auth.id != '' && user = @request.auth.id",
      fields: [
        {
          name: 'user',
          type: 'relation',
          required: true,
          collectionId: usersCollection.id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        {
          name: 'talha',
          type: 'relation',
          required: true,
          collectionId: talhas.id,
          cascadeDelete: true,
          maxSelect: 1,
        },
        { name: 'talha_nome', type: 'text' },
        { name: 'data_voo', type: 'date', required: true },
        { name: 'vari', type: 'number', required: true },
        { name: 'exg', type: 'number', required: true },
        { name: 'gli', type: 'number', required: true },
        { name: 'tgi', type: 'number', required: true },
        { name: 'versao_plugin', type: 'text' },
        { name: 'raster_nome', type: 'text' },
        { name: 'detalhes_json', type: 'text' },
        { name: 'created', type: 'autodate', onCreate: true, onUpdate: false },
        { name: 'updated', type: 'autodate', onCreate: true, onUpdate: true },
      ],
      indexes: [
        'CREATE INDEX idx_plugin_resultados_user ON plugin_resultados (user)',
        'CREATE INDEX idx_plugin_resultados_talha ON plugin_resultados (talha)',
      ],
    })
    app.save(pluginResultados)
  },
  (app) => {
    try {
      const pluginResultados = app.findCollectionByNameOrId('plugin_resultados')
      app.delete(pluginResultados)
    } catch (_) {}
    try {
      const analises = app.findCollectionByNameOrId('analises')
      app.delete(analises)
    } catch (_) {}
    try {
      const talhas = app.findCollectionByNameOrId('talhas')
      app.delete(talhas)
    } catch (_) {}
  },
)
