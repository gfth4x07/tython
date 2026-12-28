#DESATUALIZADO
## `tython/lexicons/`
Cada arquivo descreve **como é** um tipo de registro: quais campos existem, quais são obrigatórios, tipos e limites. O formato é inspirado nos lexicons do AT Protocol:

```json
{
  "lexicon": 1,
  "id": "tython.interesse",
  "defs": {
    "main": {
      "type": "record",
      "record": {
        "type": "object",
        "required": ["conhecimento", "criadoEm"],
        "properties": {
          "conhecimento": { "type": "string", "maxLength": 64 },
          "criadoEm": { "type": "string", "format": "datetime" }
        }
      }
    }
  }
}
```

Tipos de campo que o validador entende hoje: `object`, `string` (com `maxLength`, `enum` e `format: datetime`), `array` (com `maxLength` e `items`) e `integer`.
