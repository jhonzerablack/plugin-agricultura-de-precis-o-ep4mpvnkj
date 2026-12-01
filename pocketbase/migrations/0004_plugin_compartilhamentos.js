// Cria a coleção plugin_compartilhamentos: relatórios PDF enviados pelo plugin QGIS
// para serem compartilhados no Painel via link público (/relatorio/:id).
migrate(
  (app) => {
    const collection = new Collection({
      name: 'plugin_compartilhamentos',
      type: 'base',
      // Coleção de uso interno via hooks (superuser); leitura pública só pelo hook /:id.
      listRule: null,
      viewRule: null,
      createRule: null,
      updateRule: null,
      deleteRule: null,
      fields: [
        { name: 'pdf', type: 'text', required: true, maxSize: 0 },
        { name: 'talhao', type: 'text' },
        { name: 'data', type: 'text' },
        { name: 'versao', type: 'text' },
        { name: 'criado', type: 'autodate', onCreate: true, onUpdate: false },
      ],
      indexes: [
        'CREATE INDEX idx_plugin_compartilhamentos_talhao ON plugin_compartilhamentos (talhao)',
      ],
    })
    app.save(collection)
  },
  (app) => {
    const collection = app.findCollectionByNameOrId('plugin_compartilhamentos')
    app.delete(collection)
  },
)
