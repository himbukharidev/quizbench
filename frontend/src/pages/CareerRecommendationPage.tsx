import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
  type RefObject,
} from 'react';
import { ErrorPanel, LineSkeleton, PageLoader, Spinner } from '../components/Feedback';
import { CheckIcon, CloseIcon, CompassIcon, RefreshIcon, SearchIcon } from '../components/Icons';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { api, friendlyError } from '../lib/api';
import { isAbortError } from '../lib/errors';
import type {
  CareerCategoryOption,
  CareerNamedOption,
  CareerOptions,
  CareerProfileInput,
  CareerRecommendation,
  CareerRecommendationResponse,
} from '../lib/types';
import './CareerRecommendationPage.css';

type RequiredKey = 'interests' | 'skills' | 'abilities' | 'subjects' | 'techAreas';
type SelectionKey = RequiredKey | 'softwareTools';
type FieldErrors = Partial<Record<RequiredKey, string>>;

interface SelectionState {
  interests: string[];
  skills: string[];
  abilities: string[];
  subjects: string[];
  techAreas: string[];
  softwareTools: string[];
}

const REQUIRED_FIELDS: RequiredKey[] = ['interests', 'skills', 'abilities', 'subjects', 'techAreas'];

const REQUIRED_META: Record<RequiredKey, { label: string; singular: string }> = {
  interests: { label: 'Interests', singular: 'interest' },
  skills: { label: 'Skills', singular: 'skill' },
  abilities: { label: 'Abilities', singular: 'ability' },
  subjects: { label: 'Subjects', singular: 'subject' },
  techAreas: { label: 'Technology areas', singular: 'technology area' },
};

const SKILL_ORDER = ['Essential', 'Transferable'];
const ABILITY_ORDER = ['Cognitive', 'Psychomotor', 'Physical', 'Sensory'];

function emptySelection(): SelectionState {
  return {
    interests: [],
    skills: [],
    abilities: [],
    subjects: [],
    techAreas: [],
    softwareTools: [],
  };
}

function sectionId(key: RequiredKey): string {
  return `career-section-${key}`;
}

function formatMatchScore(score: number): string {
  if (!Number.isFinite(score)) return '0%';
  const clamped = Math.max(0, Math.min(1, score));
  return `${(clamped * 100).toFixed(1)}%`;
}

function groupOptions(items: CareerCategoryOption[], order: string[]) {
  const groups: Array<{ category: string; items: string[] }> = [];
  const known = new Set(order);
  for (const category of order) {
    groups.push({
      category,
      items: items.filter((item) => item.category === category).map((item) => item.name),
    });
  }
  for (const item of items) {
    if (known.has(item.category)) continue;
    const existing = groups.find((group) => group.category === item.category);
    if (existing) existing.items.push(item.name);
    else groups.push({ category: item.category, items: [item.name] });
  }
  return groups.filter((group) => group.items.length > 0);
}

function countSelected(selected: string[], names: string[]): number {
  const lookup = new Set(selected);
  let count = 0;
  for (const name of names) {
    if (lookup.has(name)) count += 1;
  }
  return count;
}

function FormSection({
  id,
  number,
  title,
  hint,
  required,
  selectedCount,
  error,
  children,
}: {
  id: string;
  number: string;
  title: string;
  hint: string;
  required: boolean;
  selectedCount: number;
  error?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      className={`career-section${error ? ' has-error' : ''}`}
      aria-labelledby={`${id}-title`}
      tabIndex={-1}
    >
      <div className="career-section__head">
        <div>
          <p className="career-section__kicker">
            <span className="career-section__num" aria-hidden="true">
              {number}
            </span>
            {required ? 'Required' : 'Optional'}
          </p>
          <h2 id={`${id}-title`}>{title}</h2>
          <p className="career-section__hint">{hint}</p>
        </div>
        <span className={`career-section__count${selectedCount > 0 ? ' has-selection' : ''}`}>
          {selectedCount} selected
        </span>
      </div>
      {error && (
        <p className="field__error career-section__error" role="alert">
          {error}
        </p>
      )}
      {children}
    </section>
  );
}

function OptionCard({
  option,
  selected,
  onToggle,
}: {
  option: CareerNamedOption;
  selected: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      className={`career-option${selected ? ' is-selected' : ''}`}
      aria-pressed={selected}
      onClick={onToggle}
    >
      <span className="career-option__top">
        <span className="career-option__name">{option.name}</span>
        <span className="career-option__mark" aria-hidden="true">
          {selected && <CheckIcon size={13} />}
        </span>
      </span>
      <span className="career-option__desc">{option.description}</span>
    </button>
  );
}

function ToggleChip({
  label,
  selected,
  onToggle,
}: {
  label: string;
  selected: boolean;
  onToggle: () => void;
}) {
  return (
    <button
      type="button"
      className={`career-chip${selected ? ' is-selected' : ''}`}
      aria-pressed={selected}
      onClick={onToggle}
    >
      {selected && <CheckIcon size={12} />}
      <span>{label}</span>
    </button>
  );
}

function TagRow({
  label,
  items,
  tone,
}: {
  label: string;
  items: string[];
  tone: 'match' | 'build' | 'outline';
}) {
  if (items.length === 0) return null;
  return (
    <div className="career-result__group">
      <h4>{label}</h4>
      <div className="career-chip-wrap career-chip-wrap--static">
        {items.map((item) => (
          <span key={item} className={`career-tag career-tag--${tone}`}>
            {item}
          </span>
        ))}
      </div>
    </div>
  );
}

function ResultCard({ rec, rank }: { rec: CareerRecommendation; rank: number }) {
  const matchedAbilities = new Set(rec.matching_abilities);
  const meterWidth = `${Math.max(0, Math.min(100, rec.score * 100))}%`;

  return (
    <article className={`career-result${rank === 1 ? ' career-result--top' : ''}`}>
      <div className="career-result__head">
        <div className="career-result__identity">
          <span className="career-result__rank" aria-label={`Rank ${rank}`}>
            {String(rank).padStart(2, '0')}
          </span>
          <div>
            <h3 className="career-result__title">{rec.title}</h3>
            <p className="career-result__code">O*NET-SOC {rec.occupation_code}</p>
          </div>
        </div>
        <div className="career-result__score">
          <span className="career-result__score-value">{formatMatchScore(rec.score)}</span>
          <span className="career-result__score-label">match score</span>
        </div>
      </div>

      <div className="career-result__meter" aria-hidden="true">
        <span className="career-result__meter-fill" style={{ width: meterWidth }} />
      </div>

      <p className="career-result__explanation">{rec.explanation}</p>
      <p className="career-result__description">{rec.description}</p>

      <div className="career-result__groups">
        <TagRow label="Matching skills" items={rec.matching_skills} tone="match" />
        <TagRow label="Skills to build" items={rec.skills_to_improve} tone="build" />
        {rec.relevant_abilities.length > 0 && (
          <div className="career-result__group">
            <h4>Relevant abilities</h4>
            <div className="career-chip-wrap career-chip-wrap--static">
              {rec.relevant_abilities.map((ability) => {
                const matched = matchedAbilities.has(ability);
                return (
                  <span
                    key={ability}
                    className={`career-tag ${matched ? 'career-tag--match' : 'career-tag--soft'}`}
                  >
                    {matched && <CheckIcon size={12} />}
                    {ability}
                  </span>
                );
              })}
            </div>
          </div>
        )}
        <TagRow label="Matched interests" items={rec.matching_interests} tone="match" />
        <TagRow label="Matched subjects" items={rec.matching_subjects} tone="match" />
        <TagRow label="Related software" items={rec.related_software} tone="outline" />
      </div>
    </article>
  );
}

function CareerResults({
  result,
  stale,
  submitting,
  error,
  onRefresh,
  sectionRef,
}: {
  result: CareerRecommendationResponse;
  stale: boolean;
  submitting: boolean;
  error: string | null;
  onRefresh: () => void;
  sectionRef: RefObject<HTMLElement | null>;
}) {
  return (
    <section
      className="career-results"
      ref={sectionRef}
      aria-labelledby="career-results-title"
      tabIndex={-1}
    >
      <div className="career-results__head">
        <div>
          <p className="career-results__kicker">Your matches</p>
          <h2 id="career-results-title">Closest occupations for your profile</h2>
          <p className="career-results__sub">
            Ranked by the career neural net across {result.occupation_count.toLocaleString()} O*NET
            occupations. Treat these as directions to explore, not a verdict.
          </p>
        </div>
        <span className="career-results__count">Top {result.recommendations.length}</span>
      </div>

      {stale && (
        <div className="career-stale" role="status">
          <div className="career-stale__row">
            <span>
              <strong>Your selections changed.</strong> These matches were scored for your previous
              profile.
            </span>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={onRefresh}
              disabled={submitting}
            >
              {submitting ? <Spinner /> : <RefreshIcon size={14} />}
              {submitting ? 'Refreshing…' : 'Refresh matches'}
            </button>
          </div>
          {error && (
            <p className="career-stale__error" role="alert">
              {error}
            </p>
          )}
        </div>
      )}

      <ol className="career-result-list">
        {result.recommendations.map((rec, index) => (
          <li key={rec.occupation_code}>
            <ResultCard rec={rec} rank={index + 1} />
          </li>
        ))}
      </ol>

      <p className="career-results__note">{result.score_note}</p>
    </section>
  );
}

export default function CareerRecommendationPage() {
  useDocumentTitle('Career match — Quizbench');

  const [options, setOptions] = useState<CareerOptions | null>(null);
  const [optionsLoading, setOptionsLoading] = useState(true);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [selection, setSelection] = useState<SelectionState>(emptySelection);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<CareerRecommendationResponse | null>(null);
  const [stale, setStale] = useState(false);
  const [toolQuery, setToolQuery] = useState('');

  const requestRef = useRef<AbortController | null>(null);
  const resultsRef = useRef<HTMLElement | null>(null);
  const shouldScrollRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    setOptionsLoading(true);
    setOptionsError(null);
    api
      .careerOptions(controller.signal)
      .then((data) => {
        if (cancelled) return;
        setOptions(data);
        setOptionsLoading(false);
      })
      .catch((loadError: unknown) => {
        if (cancelled || isAbortError(loadError)) return;
        setOptionsError(friendlyError(loadError));
        setOptionsLoading(false);
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [reloadKey]);

  useEffect(() => {
    return () => requestRef.current?.abort();
  }, []);

  useEffect(() => {
    if (!result || !shouldScrollRef.current) return;
    shouldScrollRef.current = false;
    const target = resultsRef.current;
    if (!target) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    target.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
  }, [result]);

  const groups = useMemo(() => {
    if (!options) return null;
    return {
      skills: groupOptions(options.skills, SKILL_ORDER),
      abilities: groupOptions(options.abilities, ABILITY_ORDER),
    };
  }, [options]);

  const filteredTools = useMemo(() => {
    if (!options) return [];
    const needle = toolQuery.trim().toLowerCase();
    if (!needle) return options.software_tools;
    return options.software_tools.filter((tool) => tool.toLowerCase().includes(needle));
  }, [options, toolQuery]);

  const toggle = (key: SelectionKey, value: string) => {
    setSelection((current) => {
      const exists = current[key].includes(value);
      return {
        ...current,
        [key]: exists ? current[key].filter((item) => item !== value) : [...current[key], value],
      };
    });
    if (key !== 'softwareTools') {
      setFieldErrors((current) => {
        if (!(key in current)) return current;
        const next = { ...current };
        delete next[key];
        return next;
      });
    }
    setFormError(null);
    if (result) setStale(true);
  };

  const clearTools = () => {
    setSelection((current) => ({ ...current, softwareTools: [] }));
    setFormError(null);
    if (result) setStale(true);
  };

  const runRecommendation = async (): Promise<void> => {
    const errors: FieldErrors = {};
    for (const key of REQUIRED_FIELDS) {
      if (selection[key].length === 0) {
        errors[key] = `Select at least one ${REQUIRED_META[key].singular}.`;
      }
    }

    if (Object.keys(errors).length > 0) {
      requestRef.current?.abort();
      requestRef.current = null;
      setSubmitting(false);
      setFieldErrors(errors);
      setFormError('Pick at least one option in each required section so the model has something to match.');
      const firstMissing = REQUIRED_FIELDS.find((key) => errors[key]);
      if (firstMissing) {
        const targetId = sectionId(firstMissing);
        window.requestAnimationFrame(() => {
          const element = document.getElementById(targetId);
          element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
          element?.focus({ preventScroll: true });
        });
      }
      return;
    }

    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setFieldErrors({});
    setFormError(null);
    setSubmitting(true);

    const profile: CareerProfileInput = {
      interests: selection.interests,
      skills: selection.skills,
      abilities: selection.abilities,
      subjects: selection.subjects,
      techAreas: selection.techAreas,
      softwareTools: selection.softwareTools,
    };

    try {
      const response = await api.recommendCareer(profile, controller.signal);
      if (requestRef.current !== controller) return;
      shouldScrollRef.current = true;
      setResult(response);
      setStale(false);
    } catch (error) {
      if (isAbortError(error) || requestRef.current !== controller) return;
      setFormError(friendlyError(error));
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setSubmitting(false);
      }
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void runRecommendation();
  };

  const handleReset = () => {
    requestRef.current?.abort();
    requestRef.current = null;
    setSubmitting(false);
    setSelection(emptySelection());
    setFieldErrors({});
    setFormError(null);
    setResult(null);
    setStale(false);
    setToolQuery('');
  };

  const requiredReady = REQUIRED_FIELDS.filter((key) => selection[key].length > 0).length;

  return (
    <div className="career">
      <header className="page-head career-head">
        <p className="career-head__eyebrow">
          <CompassIcon size={15} />
          Career compass
        </p>
        <h1>Find work that fits how you think.</h1>
        <p className="lede">
          Pick the interests, skills, abilities, subjects, and technology areas that sound like you.
          A neural net compares your profile with {options ? options.occupation_count.toLocaleString() : '910'}{' '}
          O*NET occupations, then explains the five closest matches.
        </p>
        {options && (
          <ul className="career-head__facts" aria-label="About career matching">
            <li>
              <strong>{options.occupation_count.toLocaleString()}</strong> occupations
            </li>
            <li>
              <strong>Top 5</strong> explained matches
            </li>
            <li>
              <strong>O*NET 31.1</strong> profiles
            </li>
            <li>Your profile is not saved</li>
          </ul>
        )}
      </header>

      {optionsLoading && (
        <div className="career-loading" aria-busy="true">
          <PageLoader label="Loading profile options from O*NET…" />
          <div className="career-loading__lines">
            <LineSkeleton width="30%" height={12} />
            <LineSkeleton width="54%" height={26} />
            <LineSkeleton width="100%" height={74} />
            <LineSkeleton width="100%" height={74} />
          </div>
        </div>
      )}

      {!optionsLoading && optionsError && (
        <ErrorPanel
          title="Career options did not load"
          message={optionsError}
          onRetry={() => setReloadKey((key) => key + 1)}
        />
      )}

      {!optionsLoading && !optionsError && options && groups && (
        <>
          <form className="career-form" onSubmit={handleSubmit} noValidate>
            <FormSection
              id={sectionId('interests')}
              number="01"
              title="What kind of work interests you?"
              hint="Choose the work styles that sound like you. Pick one or more."
              required
              selectedCount={selection.interests.length}
              error={fieldErrors.interests}
            >
              <div className="career-option-grid career-option-grid--interests">
                {options.interests.map((interest) => (
                  <OptionCard
                    key={interest.name}
                    option={interest}
                    selected={selection.interests.includes(interest.name)}
                    onToggle={() => toggle('interests', interest.name)}
                  />
                ))}
              </div>
            </FormSection>

            <FormSection
              id={sectionId('skills')}
              number="02"
              title="Which skills do you want to use?"
              hint="Essential skills are core to nearly every job. Transferable skills carry across roles and industries."
              required
              selectedCount={selection.skills.length}
              error={fieldErrors.skills}
            >
              <div className="career-groups">
                {groups.skills.map((group) => (
                  <div className="career-group" key={group.category}>
                    <div className="career-group__head">
                      <h3>{group.category} skills</h3>
                      <span>
                        {countSelected(selection.skills, group.items)} / {group.items.length}
                      </span>
                    </div>
                    <div className="career-chip-wrap">
                      {group.items.map((name) => (
                        <ToggleChip
                          key={name}
                          label={name}
                          selected={selection.skills.includes(name)}
                          onToggle={() => toggle('skills', name)}
                        />
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </FormSection>

            <FormSection
              id={sectionId('abilities')}
              number="03"
              title="Which abilities feel like strengths?"
              hint="Abilities are the mental, physical, sensory, and motor capacities you rely on. Choose what fits you."
              required
              selectedCount={selection.abilities.length}
              error={fieldErrors.abilities}
            >
              <div className="career-groups">
                {groups.abilities.map((group) => (
                  <div className="career-group" key={group.category}>
                    <div className="career-group__head">
                      <h3>{group.category} abilities</h3>
                      <span>
                        {countSelected(selection.abilities, group.items)} / {group.items.length}
                      </span>
                    </div>
                    <div className="career-chip-wrap">
                      {group.items.map((name) => (
                        <ToggleChip
                          key={name}
                          label={name}
                          selected={selection.abilities.includes(name)}
                          onToggle={() => toggle('abilities', name)}
                        />
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </FormSection>

            <FormSection
              id={sectionId('subjects')}
              number="04"
              title="Which subjects do you enjoy?"
              hint="Pick the school subjects you would happily study more of."
              required
              selectedCount={selection.subjects.length}
              error={fieldErrors.subjects}
            >
              <div className="career-option-grid career-option-grid--subjects">
                {options.subjects.map((subject) => (
                  <OptionCard
                    key={subject.name}
                    option={subject}
                    selected={selection.subjects.includes(subject.name)}
                    onToggle={() => toggle('subjects', subject.name)}
                  />
                ))}
              </div>
            </FormSection>

            <FormSection
              id={sectionId('techAreas')}
              number="05"
              title="Which technology areas pull you in?"
              hint="Think about the tools and systems you want to work with, not just ones you already know."
              required
              selectedCount={selection.techAreas.length}
              error={fieldErrors.techAreas}
            >
              <div className="career-option-grid career-option-grid--tech">
                {options.tech_areas.map((area) => (
                  <OptionCard
                    key={area.name}
                    option={area}
                    selected={selection.techAreas.includes(area.name)}
                    onToggle={() => toggle('techAreas', area.name)}
                  />
                ))}
              </div>
            </FormSection>

            <FormSection
              id="career-section-softwareTools"
              number="06"
              title="Which software tools do you use or want to use?"
              hint="Optional. Add tools to sharpen your matches, or leave this empty if you are not sure yet."
              required={false}
              selectedCount={selection.softwareTools.length}
            >
              <div className="career-tools__bar">
                <div className="career-tools__search">
                  <SearchIcon size={17} />
                  <input
                    type="search"
                    className="input career-tools__input"
                    aria-label="Search software tools"
                    placeholder="Search tools, for example Excel, Python, AutoCAD"
                    value={toolQuery}
                    onChange={(event) => setToolQuery(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter') event.preventDefault();
                      if (event.key === 'Escape') setToolQuery('');
                    }}
                  />
                  {toolQuery && (
                    <button
                      type="button"
                      className="career-tools__clear-search"
                      aria-label="Clear tool search"
                      onClick={() => setToolQuery('')}
                    >
                      <CloseIcon size={15} />
                    </button>
                  )}
                </div>
                <span className="career-tools__result">
                  {toolQuery.trim()
                    ? `${filteredTools.length} of ${options.software_tools.length} tools`
                    : `${options.software_tools.length} tools`}
                </span>
              </div>

              {selection.softwareTools.length > 0 && (
                <p className="career-tools__note">
                  {selection.softwareTools.length} selected. They stay chosen while you search.{' '}
                  <button type="button" className="text-button" onClick={clearTools}>
                    Clear tools
                  </button>
                </p>
              )}

              <div className="career-tool-pool">
                {filteredTools.length > 0 ? (
                  <div className="career-chip-wrap">
                    {filteredTools.map((tool) => (
                      <ToggleChip
                        key={tool}
                        label={tool}
                        selected={selection.softwareTools.includes(tool)}
                        onToggle={() => toggle('softwareTools', tool)}
                      />
                    ))}
                  </div>
                ) : (
                  <p className="career-tools__empty">
                    No tools match “{toolQuery.trim()}”. Try a shorter word or clear the search.
                  </p>
                )}
              </div>
            </FormSection>

            <div className="career-action">
              <div className="career-action__info">
                <p className="career-action__title">
                  {result ? 'Want to explore another mix?' : 'Ready when you are.'}
                </p>
                <p className="career-action__text">
                  {requiredReady} of {REQUIRED_FIELDS.length} required sections ready
                  {selection.softwareTools.length > 0
                    ? ` · ${selection.softwareTools.length} optional tools added`
                    : ' · software tools optional'}
                  . Your profile is sent only for this match.
                </p>
                <ul className="career-checklist" aria-label="Required sections">
                  {REQUIRED_FIELDS.map((key) => {
                    const done = selection[key].length > 0;
                    return (
                      <li key={key} className={done ? 'is-done' : ''}>
                        <span className="career-checklist__mark" aria-hidden="true">
                          {done && <CheckIcon size={12} />}
                        </span>
                        {REQUIRED_META[key].label}
                        <span className="sr-only">{done ? ' ready' : ' missing'}</span>
                      </li>
                    );
                  })}
                </ul>
                {formError && (
                  <div className="form-alert career-action__error" role="alert">
                    {formError}
                  </div>
                )}
              </div>
              <div className="career-action__buttons">
                <button type="submit" className="btn btn--primary btn--lg" disabled={submitting}>
                  {submitting ? (
                    <>
                      <Spinner light />
                      Matching…
                    </>
                  ) : (
                    <>
                      <CompassIcon size={18} />
                      {result ? 'Match again' : 'Match my profile'}
                    </>
                  )}
                </button>
                <button
                  type="button"
                  className="btn btn--ghost career-action__reset"
                  onClick={handleReset}
                  disabled={submitting}
                >
                  Reset
                </button>
              </div>
            </div>
          </form>

          {result && (
            <CareerResults
              result={result}
              stale={stale}
              submitting={submitting}
              error={stale ? formError : null}
              onRefresh={() => void runRecommendation()}
              sectionRef={resultsRef}
            />
          )}
        </>
      )}
    </div>
  );
}
