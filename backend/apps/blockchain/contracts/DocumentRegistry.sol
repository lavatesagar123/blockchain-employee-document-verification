// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title DocumentRegistry
 * @notice Immutable cryptographic registry for TrustDoc employment credentials.
 * @dev Stores ONLY non-PII hashes, company references, timestamps, versions, and status flags.
 *      Never store complete PDFs or employee personal information on-chain.
 */
contract DocumentRegistry {
    enum DocStatus {
        None,
        Active,
        Revoked,
        Superseded
    }

    struct DocumentRecord {
        bytes32 documentHash;
        address issuer;
        bytes32 companyRef;
        string documentType;
        uint256 timestamp;
        DocStatus status;
        uint256 version;
        string previousVersionId;
    }

    address public admin;
    mapping(address => bool) public authorizedIssuers;
    mapping(bytes32 => bool) public authorizedCompanies;
    mapping(address => bytes32) public walletToCompanyRef;
    mapping(string => DocumentRecord) private documents;
    uint256 public totalDocuments;

    event AdminTransferred(address indexed previousAdmin, address indexed newAdmin);
    event CompanyAuthorized(bytes32 indexed companyRef, address indexed companyWallet, uint256 timestamp);
    event CompanyRevoked(bytes32 indexed companyRef, address indexed companyWallet, uint256 timestamp);
    event IssuerAuthorized(address indexed issuer, bytes32 indexed companyRef);
    event IssuerRevoked(address indexed issuer);
    event DocumentRegistered(
        string indexed documentIdHash,
        string documentId,
        bytes32 indexed documentHash,
        address indexed issuer,
        bytes32 companyRef,
        string documentType,
        uint256 timestamp,
        uint256 version
    );
    event DocumentSuperseded(
        string indexed previousDocumentIdHash,
        string previousDocumentId,
        string newDocumentId,
        uint256 timestamp
    );
    event DocumentRevoked(
        string indexed documentIdHash,
        string documentId,
        address indexed revokedBy,
        string reason,
        uint256 timestamp
    );

    modifier onlyAdmin() {
        require(msg.sender == admin, "DocumentRegistry: caller is not admin");
        _;
    }

    modifier onlyAuthorizedIssuer() {
        require(
            msg.sender == admin || authorizedIssuers[msg.sender],
            "DocumentRegistry: caller is not an authorized issuer or signing service"
        );
        _;
    }

    constructor() {
        admin = msg.sender;
        authorizedIssuers[msg.sender] = true;
    }

    function transferAdmin(address newAdmin) external onlyAdmin {
        require(newAdmin != address(0), "DocumentRegistry: zero admin address");
        address prev = admin;
        admin = newAdmin;
        authorizedIssuers[newAdmin] = true;
        emit AdminTransferred(prev, newAdmin);
    }

    function authorizeCompany(bytes32 companyRef, address companyWallet) external onlyAdmin {
        require(companyRef != bytes32(0), "DocumentRegistry: invalid companyRef");
        authorizedCompanies[companyRef] = true;
        if (companyWallet != address(0)) {
            authorizedIssuers[companyWallet] = true;
            walletToCompanyRef[companyWallet] = companyRef;
            emit IssuerAuthorized(companyWallet, companyRef);
        }
        emit CompanyAuthorized(companyRef, companyWallet, block.timestamp);
    }

    function revokeCompany(bytes32 companyRef, address companyWallet) external onlyAdmin {
        require(companyRef != bytes32(0), "DocumentRegistry: invalid companyRef");
        authorizedCompanies[companyRef] = false;
        if (companyWallet != address(0)) {
            authorizedIssuers[companyWallet] = false;
            emit IssuerRevoked(companyWallet);
        }
        emit CompanyRevoked(companyRef, companyWallet, block.timestamp);
    }

    function authorizeIssuer(address issuer, bytes32 companyRef) external onlyAdmin {
        require(issuer != address(0), "DocumentRegistry: zero issuer address");
        require(companyRef != bytes32(0), "DocumentRegistry: invalid companyRef");
        authorizedIssuers[issuer] = true;
        authorizedCompanies[companyRef] = true;
        walletToCompanyRef[issuer] = companyRef;
        emit IssuerAuthorized(issuer, companyRef);
        emit CompanyAuthorized(companyRef, issuer, block.timestamp);
    }

    function revokeIssuer(address issuer) external onlyAdmin {
        require(issuer != address(0) && issuer != admin, "DocumentRegistry: cannot revoke admin issuer");
        authorizedIssuers[issuer] = false;
        emit IssuerRevoked(issuer);
    }

    /**
     * @notice Register a new immutable SHA-256 document hash on-chain.
     * @dev Rejects duplicates so historical blockchain proofs can never be overwritten.
     */
    function registerDocument(
        string calldata documentId,
        bytes32 documentHash,
        bytes32 companyRef,
        string calldata documentType,
        uint256 version,
        string calldata previousVersionId
    ) external onlyAuthorizedIssuer {
        require(bytes(documentId).length > 0, "DocumentRegistry: documentId required");
        require(documentHash != bytes32(0), "DocumentRegistry: documentHash required");
        require(companyRef != bytes32(0), "DocumentRegistry: companyRef required");
        require(authorizedCompanies[companyRef], "DocumentRegistry: company not authorized");
        require(documents[documentId].status == DocStatus.None, "DocumentRegistry: document already registered");
        require(version >= 1, "DocumentRegistry: version must be >= 1");

        // If dedicated non-admin company wallet submits directly, enforce it matches companyRef
        if (msg.sender != admin && walletToCompanyRef[msg.sender] != bytes32(0)) {
            require(
                walletToCompanyRef[msg.sender] == companyRef,
                "DocumentRegistry: issuer wallet mismatch"
            );
        }

        if (bytes(previousVersionId).length > 0) {
            DocumentRecord storage prevDoc = documents[previousVersionId];
            require(prevDoc.status != DocStatus.None, "DocumentRegistry: previous version not found");
            require(
                msg.sender == admin || msg.sender == prevDoc.issuer,
                "DocumentRegistry: not authorized to supersede previous version"
            );
            require(prevDoc.companyRef == companyRef, "DocumentRegistry: companyRef mismatch on reissue");
            require(version > prevDoc.version, "DocumentRegistry: reissue version must increase");

            if (prevDoc.status == DocStatus.Active) {
                prevDoc.status = DocStatus.Superseded;
                emit DocumentSuperseded(previousVersionId, previousVersionId, documentId, block.timestamp);
            }
        }

        documents[documentId] = DocumentRecord({
            documentHash: documentHash,
            issuer: msg.sender,
            companyRef: companyRef,
            documentType: documentType,
            timestamp: block.timestamp,
            status: DocStatus.Active,
            version: version,
            previousVersionId: previousVersionId
        });
        totalDocuments += 1;

        emit DocumentRegistered(
            documentId,
            documentId,
            documentHash,
            msg.sender,
            companyRef,
            documentType,
            block.timestamp,
            version
        );
    }

    /**
     * @notice Cryptographically verify a document ID and optional uploaded SHA-256 hash.
     */
    function verifyDocument(
        string calldata documentId,
        bytes32 uploadedHash
    )
        external
        view
        returns (
            bool exists,
            bool hashMatches,
            bool issuerAuthorized,
            DocStatus status,
            address issuer,
            bytes32 storedHash,
            uint256 timestamp,
            uint256 version
        )
    {
        DocumentRecord storage record = documents[documentId];
        if (record.status == DocStatus.None) {
            return (false, false, false, DocStatus.None, address(0), bytes32(0), 0, 0);
        }

        bool matches = (uploadedHash == bytes32(0)) ? true : (record.documentHash == uploadedHash);
        bool issuerValid = authorizedCompanies[record.companyRef] &&
            (record.issuer == admin || authorizedIssuers[record.issuer]);

        return (
            true,
            matches,
            issuerValid,
            record.status,
            record.issuer,
            record.documentHash,
            record.timestamp,
            record.version
        );
    }

    /**
     * @notice Revoke a previously registered document.
     */
    function revokeDocument(string calldata documentId, string calldata reason) external {
        DocumentRecord storage record = documents[documentId];
        require(record.status != DocStatus.None, "DocumentRegistry: document not found");
        require(
            msg.sender == admin || (msg.sender == record.issuer && authorizedIssuers[msg.sender]),
            "DocumentRegistry: caller not authorized to revoke"
        );
        require(record.status != DocStatus.Revoked, "DocumentRegistry: document already revoked");

        record.status = DocStatus.Revoked;
        emit DocumentRevoked(documentId, documentId, msg.sender, reason, block.timestamp);
    }

    /**
     * @notice Retrieve full on-chain proof and status for a document ID.
     */
    function getDocument(
        string calldata documentId
    )
        external
        view
        returns (
            bytes32 documentHash,
            address issuer,
            bytes32 companyRef,
            string memory documentType,
            uint256 timestamp,
            DocStatus status,
            uint256 version,
            string memory previousVersionId
        )
    {
        DocumentRecord storage record = documents[documentId];
        return (
            record.documentHash,
            record.issuer,
            record.companyRef,
            record.documentType,
            record.timestamp,
            record.status,
            record.version,
            record.previousVersionId
        );
    }
}

