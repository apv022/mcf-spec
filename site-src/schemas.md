# Schemas

The schemas use JSON Schema Draft 2020-12. Versioned schema sets are kept
separate because a 1.0 document must be judged by 1.0 rules, not 1.1 rules.

## MCF 1.1

- [Manifest](schema-files/1.1/manifest.schema.json)
- [Lesson frontmatter](schema-files/1.1/lesson-frontmatter.schema.json)
- [Activity](schema-files/1.1/activity.schema.json)
- [Question](schema-files/1.1/question.schema.json)
- [Common definitions](schema-files/1.1/common.schema.json)
- [Capabilities](schema-files/1.1/capabilities.schema.json)
- [All 1.1 schema files](https://github.com/apv022/mcf-spec/tree/master/schemas/1.1)

## MCF 1.0

- [Manifest](schema-files/1.0/manifest.schema.json)
- [Lesson frontmatter](schema-files/1.0/lesson-frontmatter.schema.json)
- [Activity](schema-files/1.0/activity.schema.json)
- [Question](schema-files/1.0/question.schema.json)
- [All 1.0 schema files](https://github.com/apv022/mcf-spec/tree/master/schemas/1.0)

Schemas cover document shape. Cross-file references, ZIP safety, uniqueness,
Markdown structure, integrity, and other semantic rules are tested by the
conformance runner.
