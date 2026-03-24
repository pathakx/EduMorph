/**
 * EduMorph RAG API Client
 * Handles all communication with the backend
 */

const API_BASE = '/api';

/**
 * Upload a document to the RAG system
 */
export async function uploadDocument(file) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${API_BASE}/documents/upload`, {
        method: 'POST',
        body: formData
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to upload document');
    }

    return response.json();
}

/**
 * Get list of all uploaded documents
 */
export async function getDocuments() {
    const response = await fetch(`${API_BASE}/documents`);

    if (!response.ok) {
        throw new Error('Failed to fetch documents');
    }

    return response.json();
}

/**
 * Delete a document by ID
 */
export async function deleteDocument(documentId) {
    const response = await fetch(`${API_BASE}/documents/${documentId}`, {
        method: 'DELETE'
    });

    if (!response.ok) {
        throw new Error('Failed to delete document');
    }

    return response.json();
}

/**
 * Ask a question to the RAG system
 */
export async function askQuestion(question) {
    const response = await fetch(`${API_BASE}/ask`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ question })
    });

    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to get answer');
    }

    return response.json();
}

/**
 * Check backend health
 */
export async function checkHealth() {
    const response = await fetch(`${API_BASE}/health`);

    if (!response.ok) {
        throw new Error('Backend not available');
    }

    return response.json();
}

/**
 * Get system stats
 */
export async function getStats() {
    const response = await fetch(`${API_BASE}/stats`);

    if (!response.ok) {
        throw new Error('Failed to get stats');
    }

    return response.json();
}

/**
 * Generate rich flashcards from documents (backend-generated, notebook style).
 * @param {string[]} [documentIds] - Optional list of document IDs (workspace). If empty, uses all.
 * @returns {Promise<{ flashcards: Array<{ concept, deep_explanation, future_scope, past_scope, how_to_relate, study_resources }>, full_page_markdown: string }>}
 */
export async function generateFlashcards(documentIds = null) {
    const response = await fetch(`${API_BASE}/flashcards/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ document_ids: documentIds || [] })
    });

    if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || 'Failed to generate flashcards');
    }

    return response.json();
}


// ── Teacher API ───────────────────────────────────────────────────────────

export async function getClassHeatmap() {
    const res = await fetch(`${API_BASE}/teacher/heatmap`);
    if (!res.ok) throw new Error('Failed to fetch heatmap');
    return res.json();
}

export async function getTeacherAlerts() {
    const res = await fetch(`${API_BASE}/teacher/alerts`);
    if (!res.ok) throw new Error('Failed to fetch alerts');
    return res.json();
}

export async function getSyllabusCoverage(uploadedTopics, testedTopics) {
    const res = await fetch(`${API_BASE}/teacher/coverage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uploaded_topics: uploadedTopics, tested_topics: testedTopics }),
    });
    if (!res.ok) throw new Error('Failed to fetch coverage');
    return res.json();
}

export async function generateRemedialWorksheet(topic, failingConcepts = []) {
    const res = await fetch(`${API_BASE}/teacher/generate-remedial`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, failing_concepts: failingConcepts }),
    });
    if (!res.ok) throw new Error('Failed to generate remedial worksheet');
    return res.json();
}

export async function deployQuiz(quizData, studentIds) {
    const res = await fetch(`${API_BASE}/teacher/deploy-quiz`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ quiz_data: quizData, student_ids: studentIds }),
    });
    if (!res.ok) throw new Error('Failed to deploy quiz');
    return res.json();
}

export async function shareWorksheet(worksheetMarkdown, topic, studentIds) {
    const res = await fetch(`${API_BASE}/teacher/share-worksheet`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ worksheet_markdown: worksheetMarkdown, topic, student_ids: studentIds }),
    });
    if (!res.ok) throw new Error('Failed to share worksheet');
    return res.json();
}

export async function getStudents() {
    const res = await fetch(`${API_BASE}/teacher/students`);
    if (!res.ok) throw new Error('Failed to fetch students');
    return res.json();
}

// ── Student Analytics API ─────────────────────────────────────────────────

export async function getUserMastery(userId) {
    const res = await fetch(`${API_BASE}/analytics/mastery/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch mastery');
    return res.json();
}

export async function getQuizHistory(userId) {
    const res = await fetch(`${API_BASE}/analytics/history/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch history');
    return res.json();
}

export async function getExamReadiness(userId) {
    const res = await fetch(`${API_BASE}/analytics/readiness/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch readiness');
    return res.json();
}

export async function getPeerBenchmarks(userId) {
    const res = await fetch(`${API_BASE}/analytics/benchmarks/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch benchmarks');
    return res.json();
}

export async function generateStudyPath(userId, examDate, subject = 'General') {
    const res = await fetch(`${API_BASE}/analytics/study-path`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, exam_date: examDate, subject }),
    });
    if (!res.ok) throw new Error('Failed to generate study path');
    return res.json();
}

export async function runDiagnostic() {
    const res = await fetch(`${API_BASE}/analytics/run-diagnostic`, { method: 'POST' });
    if (!res.ok) throw new Error('Diagnostic failed');
    return res.json();
}

export async function getEngagementSummary() {
    const res = await fetch(`${API_BASE}/analytics/engagement`);
    if (!res.ok) throw new Error('Failed to fetch engagement');
    return res.json();
}