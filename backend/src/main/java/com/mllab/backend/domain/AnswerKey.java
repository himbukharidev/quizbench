package com.mllab.backend.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class AnswerKey {

    @Column(name = "correct_index", nullable = false)
    private int correctIndex;

    @Column(name = "correct_answer", nullable = false, length = 500)
    private String answer;

    @Column(name = "source_text", length = 4000)
    private String sourceText;

    protected AnswerKey() {
    }

    public AnswerKey(int correctIndex, String answer, String sourceText) {
        this.correctIndex = correctIndex;
        this.answer = answer;
        this.sourceText = sourceText;
    }

    public int getCorrectIndex() {
        return correctIndex;
    }

    public void setCorrectIndex(int correctIndex) {
        this.correctIndex = correctIndex;
    }

    public String getAnswer() {
        return answer;
    }

    public void setAnswer(String answer) {
        this.answer = answer;
    }

    public String getSourceText() {
        return sourceText;
    }

    public void setSourceText(String sourceText) {
        this.sourceText = sourceText;
    }
}
