SET NAMES utf8mb4;

DROP TABLE IF EXISTS `RainReadings`;

CREATE TABLE `RainReadings` (
    `Id` INT NOT NULL AUTO_INCREMENT,
    `sensorid` VARCHAR(64) NOT NULL,
    `Millimeters` DOUBLE NOT NULL,
    `DeviceTimestamp` DATETIME(6) NOT NULL,
    `CreatedAt` DATETIME(6) NOT NULL,
    PRIMARY KEY (`Id`),
    INDEX `IX_RainReadings_sensorid_DeviceTimestamp` (`sensorid`, `DeviceTimestamp`),
    INDEX `IX_RainReadings_DeviceTimestamp` (`DeviceTimestamp`),
    INDEX `IX_RainReadings_CreatedAt` (`CreatedAt`)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;
