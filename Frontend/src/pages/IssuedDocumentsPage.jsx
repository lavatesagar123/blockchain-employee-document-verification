import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { HRLayout } from '../layouts/HRLayout';
import { documentService } from '../services/documentService';
import { useToast } from '../components/Toast';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';
import { LoadingState } from '../components/LoadingState';
import { ErrorState } from '../components/ErrorState';
import { formatDate, getDocumentTypeLabel, truncateHash } from '../utils/formatters';
import { DocumentCertificate } from '../components/DocumentCertificate';
import { printCertificate } from '../utils/pdfGenerator';
import {
  FileText,
  FilePlus,
  Search,
  Eye,
  AlertTriangle,
  Copy,
  ExternalLink,
  ShieldCheck,
  Calendar,
  Download,
  Printer,
  RefreshCw
} from 'lucide-react';
import '../styles/dashboard.css';

export const IssuedDocumentsPage = () => {
  const { addToast } = useToast();

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  // Modals
  const [viewDoc, setViewDoc] = useState(null);
  const [revokeDoc, setRevokeDoc] = useState(null);
  const [revokeReason, setRevokeReason] = useState('');
  const [isRevoking, setIsRevoking] = useState(false);
  const [reissueDoc, setReissueDoc] = useState(null);
  const [reissueForm, setReissueForm] = useState({ designation: '', compensation: '', custom_description: '', remarks: '' });
  const [isReissuing, setIsReissuing] = useState(false);

  const fetchDocuments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await documentService.getIssuedDocuments({
        type: typeFilter !== 'all' ? typeFilter : undefined,
        status: statusFilter !== 'all' ? statusFilter : undefined,
        search: searchQuery.trim() || undefined
      });
      const list = Array.isArray(response) ? response : response?.results || [];
      setDocuments(list);
    } catch (err) {
      setError(err.message || 'Failed to load issued documents from API.');
    } finally {
      setLoading(false);
    }
  }, [typeFilter, statusFilter, searchQuery]);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const handleOpenRevoke = (doc) => {
    setRevokeDoc(doc);
    setRevokeReason('');
  };

  const handleOpenReissue = (doc) => {
    setReissueDoc(doc);
    setReissueForm({
      designation: doc.designation || '',
      compensation: doc.compensation || '',
      custom_description: doc.custom_description || '',
      remarks: ''
    });
  };

  const handleConfirmReissue = async () => {
    if (!reissueDoc) return;
    setIsReissuing(true);
    try {
      const payload = {
        document_type: reissueDoc.document_type || reissueDoc.type,
        recipient_name: reissueDoc.recipient_name,
        recipient_email: reissueDoc.recipient_email,
        recipient_phone: reissueDoc.recipient_phone || '',
        employee_id: reissueDoc.employee_id || '',
        designation: reissueForm.designation.trim() || reissueDoc.designation,
        department: reissueDoc.department || '',
        employment_type: reissueDoc.employment_type || 'Full Time',
        start_date: reissueDoc.start_date || null,
        end_date: reissueDoc.end_date || null,
        resignation_date: reissueDoc.resignation_date || null,
        acceptance_deadline: reissueDoc.acceptance_deadline || null,
        compensation: reissueForm.compensation.trim(),
        monthly_salary: reissueDoc.monthly_salary || '',
        location: reissueDoc.location || '',
        reporting_manager: reissueDoc.reporting_manager || '',
        signatory_name: reissueDoc.signatory_name || '',
        signatory_role: reissueDoc.signatory_role || '',
        custom_description: reissueForm.custom_description,
        remarks: reissueForm.remarks
      };
      const created = await documentService.reissueDocument(reissueDoc.verification_id || reissueDoc.id, payload);
      addToast(`Reissued as v${created.version || 2} (${created.verification_id}).`, 'success');
      setReissueDoc(null);
      fetchDocuments();
    } catch (err) {
      addToast(err.message || 'Document reissue failed.', 'error');
    } finally {
      setIsReissuing(false);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeDoc) return;
    if (!revokeReason.trim()) {
      addToast('Please provide a revocation reason.', 'warning');
      return;
    }

    setIsRevoking(true);
    try {
      await documentService.revokeDocument(revokeDoc.id || revokeDoc.verification_id, revokeReason.trim());
      addToast('Document successfully revoked on the ledger.', 'warning');
      setRevokeDoc(null);
      fetchDocuments();
    } catch (err) {
      addToast(err.message || 'Revocation failed.', 'error');
    } finally {
      setIsRevoking(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    addToast('Copied to clipboard!', 'success');
  };

  return (
    <HRLayout
      title="Issued Documents"
      subtitle="Ledger of issued credentials"
    >
      <div className="content-card-panel animate-fade-in">
        {/* Filter & Search Bar */}
        <div className="panel-header-row">
          <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <div style={{ position: 'relative', width: '280px' }}>
              <Search
                size={16}
                style={{ position: 'absolute', left: '0.85rem', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }}
              />
              <input
                type="text"
                placeholder="Search recipient or ID..."
                className="form-control"
                style={{ paddingLeft: '2.4rem', fontSize: '0.85rem', height: '38px' }}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>

            <select
              className="form-control form-select"
              style={{ width: '170px', height: '38px', fontSize: '0.85rem' }}
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="all">All Document Types</option>
              <option value="offer_letter">Offer Letter</option>
              <option value="letter_of_intent">Letter of Intent</option>
              <option value="experience_letter">Experience Letter</option>
              <option value="relieving_letter">Relieving Letter</option>
            </select>

            <select
              className="form-control form-select"
              style={{ width: '130px', height: '38px', fontSize: '0.85rem' }}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="verified">Verified / Active</option>
              <option value="revoked">Revoked</option>
            </select>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.85rem', color: '#64748b' }}>
              Total: <strong>{documents.length}</strong> credentials
            </span>
            <Link to="/hr/issue-document" className="btn btn-primary btn-sm">
              <FilePlus size={15} />
              <span>Issue Document</span>
            </Link>
          </div>
        </div>

        {/* Table */}
        {loading ? (
          <LoadingState message="Fetching issued documents from API..." />
        ) : error ? (
          <div style={{ padding: '2rem' }}>
            <ErrorState
              title="Unable to Load Issued Registry"
              message={error}
              onRetry={fetchDocuments}
            />
          </div>
        ) : (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Verification ID</th>
                  <th>Document Type</th>
                  <th>Recipient</th>
                  <th>Issue Date</th>
                  <th>Ledger Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {documents.length === 0 ? (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '3.5rem 1rem', color: '#64748b' }}>
                      <FileText size={36} style={{ color: '#cbd5e1', marginBottom: '0.5rem' }} />
                      <p style={{ margin: 0 }}>No issued documents found in the registry.</p>
                      <Link to="/hr/issue-document" className="btn btn-outline-emerald btn-sm" style={{ marginTop: '0.85rem' }}>
                        <FilePlus size={14} /> Issue a Document
                      </Link>
                    </td>
                  </tr>
                ) : (
                  documents.map((doc) => (
                    <tr key={doc.id || doc.verification_id}>
                      <td>
                        <strong className="font-mono" style={{ color: '#0f172a' }}>
                          {doc.verification_id || doc.id}
                        </strong>
                      </td>
                      <td>
                        <span style={{ fontWeight: 500 }}>
                          {getDocumentTypeLabel(doc.document_type || doc.type)}
                        </span>
                      </td>
                      <td>
                        <div>{doc.recipient_name || doc.employee_name}</div>
                        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                          {doc.recipient_email || doc.employee_email}
                        </div>
                      </td>
                      <td>{formatDate(doc.issue_date || doc.created_at, { short: true })}</td>
                      <td>
                        <StatusBadge status={doc.status || 'verified'} />
                      </td>
                      <td>
                        <div className="table-actions-group">
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => setViewDoc(doc)}
                            title="View Document Details"
                          >
                            <Eye size={13} /> View
                          </button>

                          <button
                            type="button"
                            className="btn btn-outline-emerald btn-sm"
                            onClick={async () => {
                              try {
                                const label = getDocumentTypeLabel(doc.document_type || doc.type).replace(/\s+/g, '_');
                                const docId = doc.verification_id || doc.id;
                                const res = await documentService.downloadIssuedDocument(docId, {
                                  fallbackFilename: `${label}_${docId}.pdf`
                                });
                                addToast(`Downloaded ${res.filename}`, 'success');
                              } catch (err) {
                                addToast(err.message || 'Failed to download PDF.', 'error');
                              }
                            }}
                            title="Download Secure PDF"
                          >
                            <Download size={13} />
                          </button>

                          {doc.status !== 'revoked' && doc.status !== 'superseded' && (
                            <>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => handleOpenReissue(doc)}
                                title="Reissue New Version"
                              >
                                <RefreshCw size={13} /> Reissue
                              </button>

                              <button
                                type="button"
                                className="btn btn-danger-outline btn-sm"
                                onClick={() => handleOpenRevoke(doc)}
                                title="Revoke Document"
                              >
                                <AlertTriangle size={13} /> Revoke
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* View Document Modal with Full Certificate Design */}
      <Modal
        isOpen={!!viewDoc}
        onClose={() => setViewDoc(null)}
        title={viewDoc ? `Document Inspection: ${getDocumentTypeLabel(viewDoc.document_type || viewDoc.type)}` : 'Document Inspection'}
        maxWidth="960px"
        allowFullscreen={true}
        footer={
          <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
            <Link
              to={`/verify?id=${viewDoc?.verification_id || viewDoc?.id}`}
              target="_blank"
              rel="noreferrer"
              className="btn btn-outline-emerald btn-sm"
            >
              <ExternalLink size={14} /> Open Public Verifier
            </Link>

            <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={async () => {
                  if (!viewDoc) return;
                  try {
                    const docId = viewDoc.verification_id || viewDoc.id;
                    await documentService.downloadIssuedDocument(docId, { openInNewTab: true });
                    addToast('Opening certificate PDF in new tab...', 'info');
                  } catch (err) {
                    addToast(err.message || 'Failed to open PDF.', 'error');
                  }
                }}
                className="btn btn-outline-emerald btn-sm"
                title="Open complete unclipped PDF in new tab"
              >
                <ExternalLink size={14} />
                <span>Open PDF</span>
              </button>

              <button
                type="button"
                onClick={async () => {
                  if (!viewDoc) return;
                  try {
                    const docId = viewDoc.verification_id || viewDoc.id;
                    const label = getDocumentTypeLabel(viewDoc.document_type || viewDoc.type).replace(/\s+/g, '_');
                    const name = (viewDoc.recipient_name || viewDoc.employee_name || 'Doc').replace(/\s+/g, '_');
                    await documentService.downloadIssuedDocument(docId, { fallbackFilename: `${label}_${name}.pdf` });
                    addToast('PDF downloaded successfully!', 'success');
                  } catch (err) {
                    addToast(err.message || 'Failed to download PDF.', 'error');
                  }
                }}
                className="btn btn-primary btn-sm"
              >
                <Download size={14} />
                <span>Download PDF</span>
              </button>

              <button
                type="button"
                onClick={() => printCertificate()}
                className="btn btn-secondary btn-sm"
              >
                <Printer size={14} />
                <span>Print</span>
              </button>

              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setViewDoc(null)}
              >
                Close
              </button>
            </div>
          </div>
        }
      >
        {viewDoc && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', width: '100%' }}>
            <div style={{ background: '#f8fafc', padding: '1.25rem', borderRadius: '10px', overflowX: 'auto', display: 'flex', justifyContent: 'center', width: '100%' }}>
              <DocumentCertificate
                previewId="issued-registry-cert-node"
                documentData={viewDoc}
                company={{
                  name: viewDoc.issuer_name || viewDoc.company_name || 'Organization',
                  tagline: viewDoc.company_tagline || 'Secure Documents | Trusted Future',
                  address: viewDoc.company_address || viewDoc.location || '',
                  email: viewDoc.company_email || '',
                  website: viewDoc.company_website || '',
                  city: viewDoc.company_city || '',
                  signatory_name: viewDoc.signatory_name || viewDoc.reporting_manager || '',
                  signatory_role: viewDoc.signatory_role || 'HR Manager'
                }}
                isDraft={false}
              />
            </div>

            {viewDoc.status === 'revoked' && viewDoc.revocation_reason && (
              <div style={{ background: '#fef2f2', border: '1px solid #fecaca', padding: '0.85rem 1rem', borderRadius: '8px', color: '#991b1b', fontSize: '0.85rem' }}>
                <strong>Revocation Notice:</strong>
                <p style={{ margin: '0.2rem 0 0' }}>{viewDoc.revocation_reason}</p>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Revoke Document Modal */}
      <Modal
        isOpen={!!revokeDoc}
        onClose={() => setRevokeDoc(null)}
        title="Revoke Issued Document"
        footer={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setRevokeDoc(null)}
              disabled={isRevoking}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={handleConfirmRevoke}
              disabled={isRevoking}
            >
              {isRevoking ? 'Revoking...' : 'Confirm Revocation'}
            </button>
          </>
        }
      >
        {revokeDoc && (
          <div>
            <div style={{ textAlign: 'center', marginBottom: '1.25rem' }}>
              <div style={{ width: '48px', height: '48px', borderRadius: '50%', background: '#fee2e2', color: '#dc2626', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 0.75rem' }}>
                <AlertTriangle size={24} />
              </div>
              <h4 style={{ fontSize: '1.15rem', color: '#0f172a', margin: 0 }}>
                Revoke {getDocumentTypeLabel(revokeDoc.document_type || revokeDoc.type)}
              </h4>
              <span className="font-mono" style={{ fontSize: '0.8rem', color: '#64748b' }}>
                ID: {revokeDoc.verification_id || revokeDoc.id}
              </span>
            </div>

            <p style={{ color: '#475569', fontSize: '0.875rem' }}>
              Revoking marks this credential as invalid on the verification ledger.
              Subsequent public verification queries will report the document as Revoked.
            </p>

            <div className="form-group">
              <label htmlFor="revokeReason">
                <span>Revocation Reason *</span>
                <span className="required-asterisk">Required</span>
              </label>
              <textarea
                id="revokeReason"
                rows={3}
                className="form-control"
                placeholder="State the reason for revoking this document (e.g. issued with clerical error, tenure updated, offer rescinded)..."
                value={revokeReason}
                onChange={(e) => setRevokeReason(e.target.value)}
                required
              />
            </div>
          </div>
        )}
      </Modal>

      {/* Reissue Document Modal */}
      <Modal
        isOpen={!!reissueDoc}
        onClose={() => setReissueDoc(null)}
        title="Reissue Document (New Blockchain Version)"
        footer={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setReissueDoc(null)}
              disabled={isReissuing}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleConfirmReissue}
              disabled={isReissuing}
            >
              {isReissuing ? 'Reissuing...' : 'Issue Corrected Version'}
            </button>
          </>
        }
      >
        {reissueDoc && (
          <div>
            <p style={{ color: '#475569', fontSize: '0.875rem', marginBottom: '1rem' }}>
              Generates a new PDF (v{(reissueDoc.version || 1) + 1}), registers its SHA-256 hash on the blockchain,
              and marks <strong>{reissueDoc.verification_id}</strong> as superseded while preserving history.
            </p>
            <div className="form-group">
              <label>Designation</label>
              <input
                type="text"
                className="form-control"
                value={reissueForm.designation}
                onChange={(e) => setReissueForm((prev) => ({ ...prev, designation: e.target.value }))}
              />
            </div>
            <div className="form-group">
              <label>Compensation</label>
              <input
                type="text"
                className="form-control"
                value={reissueForm.compensation}
                onChange={(e) => setReissueForm((prev) => ({ ...prev, compensation: e.target.value }))}
              />
            </div>
            <div className="form-group">
              <label>Updated Description</label>
              <textarea
                rows={4}
                className="form-control"
                value={reissueForm.custom_description}
                onChange={(e) => setReissueForm((prev) => ({ ...prev, custom_description: e.target.value }))}
              />
            </div>
            <div className="form-group">
              <label>Correction Remarks</label>
              <input
                type="text"
                className="form-control"
                placeholder="Reason for reissuing corrected version..."
                value={reissueForm.remarks}
                onChange={(e) => setReissueForm((prev) => ({ ...prev, remarks: e.target.value }))}
              />
            </div>
          </div>
        )}
      </Modal>
    </HRLayout>
  );
};
