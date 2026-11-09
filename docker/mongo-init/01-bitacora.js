/*
 * Inicialización de la bitácora de FactorTax.
 *
 * Este script se ejecuta solamente la primera vez que MongoDB
 * crea el volumen mongodata.
 *
 * La aplicación utiliza app_bitacora, que solamente puede:
 * - insertar documentos
 * - consultar documentos
 *
 * No puede actualizar ni eliminar registros.
 */

const nombreBase =
    process.env.MONGO_APP_DB || "factortax_auditoria";

const usuarioAplicacion =
    process.env.MONGO_APP_USER || "app_bitacora";

const claveAplicacion =
    process.env.MONGO_APP_PASSWORD;

if (!claveAplicacion) {
    throw new Error(
        "MONGO_APP_PASSWORD es obligatoria para inicializar la bitácora"
    );
}

const baseAuditoria = db.getSiblingDB(nombreBase);

const colecciones = baseAuditoria
    .getCollectionNames();

if (!colecciones.includes("bitacora")) {
    baseAuditoria.createCollection("bitacora");
}

baseAuditoria.bitacora.createIndex(
    {
        fecha_hora: -1,
    },
    {
        name: "idx_bitacora_fecha_hora",
    }
);

baseAuditoria.bitacora.createIndex(
    {
        usuario_id: 1,
        fecha_hora: -1,
    },
    {
        name: "idx_bitacora_usuario_fecha",
    }
);

baseAuditoria.bitacora.createIndex(
    {
        accion: 1,
        fecha_hora: -1,
    },
    {
        name: "idx_bitacora_accion_fecha",
    }
);

const nombreRol = "soloInsercionBitacora";

if (baseAuditoria.getRole(nombreRol) === null) {
    baseAuditoria.createRole({
        role: nombreRol,

        privileges: [
            {
                resource: {
                    db: nombreBase,
                    collection: "bitacora",
                },

                actions: [
                    "insert",
                    "find",
                ],
            },
        ],

        roles: [],
    });
}

if (baseAuditoria.getUser(usuarioAplicacion) === null) {
    baseAuditoria.createUser({
        user: usuarioAplicacion,
        pwd: claveAplicacion,

        roles: [
            {
                role: nombreRol,
                db: nombreBase,
            },
        ],
    });
}

print(
    "Bitácora inicializada con usuario restringido: "
    + usuarioAplicacion
);