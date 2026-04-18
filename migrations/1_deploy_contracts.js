const AuditLedger = artifacts.require("AuditLedger");

module.exports = function (deployer) {
    deployer.deploy(AuditLedger);
};
