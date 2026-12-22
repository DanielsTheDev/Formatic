-- ============================================================================
-- Migración segura: incorporación de tabla `fichas` en FormaTIC
-- Sin borrar datos existentes; asigna los proyectos y aprendices actuales a
-- la ficha inicial 3229648 (ADSO).
-- ============================================================================

USE `formatic`;

-- 1. Crear tabla fichas si no existe
CREATE TABLE IF NOT EXISTS `fichas` (
  `id_ficha` INT NOT NULL AUTO_INCREMENT,
  `codigo_ficha` VARCHAR(20) NOT NULL,
  `programa` VARCHAR(160) NOT NULL,
  `jornada` ENUM('diurna', 'nocturna', 'mixta', 'virtual') NOT NULL DEFAULT 'diurna',
  `estado` ENUM('activa', 'finalizada') NOT NULL DEFAULT 'activa',
  `id_instructor` INT NOT NULL,
  PRIMARY KEY (`id_ficha`),
  UNIQUE INDEX `codigo_ficha_UNIQUE` (`codigo_ficha` ASC),
  INDEX `fk_fichas_instructor` (`id_instructor` ASC),
  CONSTRAINT `fk_fichas_instructor`
    FOREIGN KEY (`id_instructor`)
    REFERENCES `instructores` (`id_instructor`)
) ENGINE = InnoDB DEFAULT CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci;

-- 2. Agregar columna id_ficha a proyectos (si aún no existe)
SET @col_proy := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'proyectos' AND COLUMN_NAME = 'id_ficha'
);
SET @sql_proy := IF(
    @col_proy = 0,
    'ALTER TABLE `proyectos` ADD COLUMN `id_ficha` INT NULL DEFAULT NULL, ADD INDEX `fk_proyectos_fichas` (`id_ficha`), ADD CONSTRAINT `fk_proyectos_fichas` FOREIGN KEY (`id_ficha`) REFERENCES `fichas` (`id_ficha`)',
    'SELECT 1'
);
PREPARE stmt FROM @sql_proy;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 3. Agregar columna id_ficha a aprendices (si aún no existe)
SET @col_ap := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'aprendices' AND COLUMN_NAME = 'id_ficha'
);
SET @sql_ap := IF(
    @col_ap = 0,
    'ALTER TABLE `aprendices` ADD COLUMN `id_ficha` INT NULL DEFAULT NULL, ADD INDEX `fk_aprendices_fichas` (`id_ficha`), ADD CONSTRAINT `fk_aprendices_fichas` FOREIGN KEY (`id_ficha`) REFERENCES `fichas` (`id_ficha`)',
    'SELECT 1'
);
PREPARE stmt FROM @sql_ap;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 4. Crear la ficha inicial 3229648 asociada al primer instructor existente
INSERT IGNORE INTO `fichas` (`codigo_ficha`, `programa`, `jornada`, `estado`, `id_instructor`)
SELECT '3229648', 'Análisis y Desarrollo de Software', 'diurna', 'activa', id_instructor
FROM `instructores`
ORDER BY id_instructor ASC
LIMIT 1;

-- 5. Asociar los proyectos y aprendices sin ficha a la ficha 3229648
SET @id_ficha_inicial := (SELECT id_ficha FROM `fichas` WHERE codigo_ficha = '3229648' LIMIT 1);

UPDATE `proyectos`
SET `id_ficha` = @id_ficha_inicial
WHERE `id_ficha` IS NULL AND @id_ficha_inicial IS NOT NULL;

UPDATE `aprendices`
SET `id_ficha` = @id_ficha_inicial
WHERE `id_ficha` IS NULL AND @id_ficha_inicial IS NOT NULL;
