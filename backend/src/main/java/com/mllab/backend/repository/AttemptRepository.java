package com.mllab.backend.repository;

import com.mllab.backend.domain.Attempt;
import com.mllab.backend.domain.AttemptStatus;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AttemptRepository extends JpaRepository<Attempt, Long> {

    @EntityGraph(attributePaths = {"quiz", "results", "results.question"})
    Optional<Attempt> findByIdAndOwnerId(Long id, Long ownerId);

    @EntityGraph(attributePaths = {"quiz"})
    List<Attempt> findByOwnerIdAndStatusOrderBySubmittedAtDescIdDesc(Long ownerId, AttemptStatus status);

    @EntityGraph(attributePaths = {"quiz"})
    List<Attempt> findByOwnerIdAndQuizIdAndStatusOrderBySubmittedAtDescIdDesc(Long ownerId, Long quizId, AttemptStatus status);
}
