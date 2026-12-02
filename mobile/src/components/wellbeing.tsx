import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Linking, Modal, Pressable, ScrollView, View } from 'react-native';

import { api } from '@/api';
import { useMyTeams } from '@/api/hooks';
import type { ActionFeedbackForm, Who5Form } from '@/api/types';
import { Text } from '@/components/Text';
import { Tile } from '@/components/widgets';
import { spacing, useColors } from '@/theme';
import { metricLabel } from '@/lib/format';

function Choice({
  label,
  selected,
  onPress,
  disabled = false,
}: {
  label: string;
  selected?: boolean;
  onPress: () => void;
  disabled?: boolean;
}) {
  const colors = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected, disabled }}
      onPress={onPress}
      disabled={disabled}
      style={{
        padding: spacing.sm,
        borderWidth: 1,
        borderRadius: 8,
        borderColor: selected ? colors.text : colors.border,
        marginVertical: 3,
      }}
    >
      <Text>
        {selected ? '✓ ' : ''}
        {label}
      </Text>
    </Pressable>
  );
}

export function WellbeingForms() {
  const teams = useMyTeams();
  return (
    <View style={{ gap: spacing.md }}>
      {teams.data?.map((t) => (
        <View key={t.teamId}>
          <Survey teamId={t.teamId} name={t.team} />
          <ActionFeedbackForms teamId={t.teamId} />
          <AlertSharing teamId={t.teamId} />
        </View>
      ))}
    </View>
  );
}

function Survey({ teamId, name }: { teamId: string; name: string }) {
  const query = useQuery({ queryKey: ['who5', teamId], queryFn: () => api.getWho5(teamId) });
  if (query.isError)
    return (
      <Tile>
        <Text>Could not load the voluntary well-being questionnaire.</Text>
        <Choice
          label="Retry"
          onPress={() => {
            void query.refetch();
          }}
        />
      </Tile>
    );
  if (!query.data) return null;
  return (
    <Questionnaire key={`${teamId}:${query.data.round.start}`} form={query.data} name={name} />
  );
}

function Questionnaire({ form, name }: { form: Who5Form; name: string }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [answers, setAnswers] = useState<number[]>(form.answers ?? [-1, -1, -1, -1, -1]);
  const [consent, setConsent] = useState(false);
  const save = useMutation({
    mutationFn: () => api.saveWho5(form.teamId, answers, form.consentVersion, form.round.start),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['who5', form.teamId] });
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api.withdrawWho5(form.teamId),
    onSuccess: () => {
      setAnswers([-1, -1, -1, -1, -1]);
      save.reset();
      setConsent(false);
      void client.invalidateQueries({ queryKey: ['who5', form.teamId] });
    },
  });
  return (
    <Tile>
      <Text variant="headline">WHO-5 · {name}</Text>
      <Text>
        Optional weekly questionnaire · {form.round.start} – {form.round.end}
      </Text>
      <Text>
        Responses cover {form.recall.start} – {form.recall.end} (the last two weeks).
      </Text>
      <Choice
        label={
          open
            ? 'Close questionnaire'
            : form.answers
              ? 'Review your response'
              : 'Answer questionnaire'
        }
        onPress={() => setOpen(!open)}
      />
      {open && (
        <>
          <Text>{form.instruction}</Text>
          {form.questions.map((question, i) => (
            <View key={question} style={{ marginVertical: spacing.sm }}>
              <Text>
                {i + 1}. {question}
              </Text>
              {form.scale.map((label, value) => (
                <Choice
                  key={label}
                  label={`${value} · ${label}`}
                  selected={answers[i] === value}
                  onPress={() => setAnswers(answers.map((a, j) => (j === i ? value : a)))}
                />
              ))}
            </View>
          ))}
          <Text>{form.sharing}</Text>
          <Choice
            label="I agree to this sharing for this response"
            selected={consent}
            onPress={() => setConsent(!consent)}
          />
          <Choice
            label={save.isPending ? 'Saving…' : 'Save response'}
            disabled={
              !consent || answers.some((a) => a < 0) || save.isPending || withdraw.isPending
            }
            onPress={() => save.mutate()}
          />
          {form.answers && (
            <Choice
              label="Withdraw this round’s response"
              disabled={withdraw.isPending || save.isPending}
              onPress={() => withdraw.mutate()}
            />
          )}
          {save.isSuccess && <Text>Response saved. Thank you.</Text>}
          {(save.isError || withdraw.isError) && (
            <Text>Could not save the change. Please try again.</Text>
          )}
          <Text>Weekly rounds overlap. You can skip any round.</Text>
          <Choice
            label="WHO questionnaire · © WHO 2024 · CC BY-NC-SA 3.0 IGO"
            onPress={() => {
              void Linking.openURL(form.source);
            }}
          />
        </>
      )}
    </Tile>
  );
}

export function TeamWellbeing({ teamId, week }: { teamId: string; week?: string }) {
  const query = useQuery({
    queryKey: ['team-surveys', teamId, week ?? 'last'],
    queryFn: () => api.getTeamSurveys(teamId, week),
  });
  const [evidence, setEvidence] = useState(false);
  if (query.isError)
    return (
      <Tile>
        <Text>Survey results unavailable.</Text>
        <Choice
          label="Retry"
          onPress={() => {
            void query.refetch();
          }}
        />
      </Tile>
    );
  const result = query.data?.who5;
  if (!result) return null;
  const stats = result.evidence.stats;
  const recall = stats.recall_span as { start: string; end: string } | null;
  return (
    <Tile>
      <Text variant="headline">WHO-5 · reported well-being</Text>
      <Text>
        Collected {result.collection.start} – {result.collection.end}
        {result.partial ? ' · in progress' : ''}
      </Text>
      <Text>
        {result.evidence.sufficient
          ? `${stats.mean_score} / 100 · ${result.evidence.n} respondents`
          : `${result.evidence.n} respondents · at least 5 needed`}
      </Text>
      {recall && (
        <Text>
          Responses cover {recall.start} – {recall.end}; each response recalls two weeks.
        </Text>
      )}
      <Text>{result.note}</Text>
      <Choice
        label={evidence ? 'Hide evidence' : 'View evidence and dates'}
        onPress={() => setEvidence(!evidence)}
      />
      {evidence && <Text selectable>{JSON.stringify(result.evidence, null, 2)}</Text>}
    </Tile>
  );
}

function AlertSharing({ teamId }: { teamId: string }) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ['assistant-alert-sharing', teamId],
    queryFn: () => api.getAssistantAlertSharing(teamId),
  });
  const [review, setReview] = useState(false);
  const save = useMutation({
    mutationFn: (enabled: boolean) =>
      api.setAssistantAlertSharing(teamId, enabled, query.data?.consentVersion),
    onSuccess: () => {
      setReview(false);
      void client.invalidateQueries({ queryKey: ['assistant-alert-sharing', teamId] });
    },
  });
  if (!query.data) return null;
  return (
    <Tile>
      <Text variant="headline">Supervisor assistant access · check-ins</Text>
      <Text>{query.data.enabled ? 'On' : 'Off by default'}</Text>
      {review && <Text>{query.data.wording}</Text>}
      <Choice
        label={
          query.data.enabled
            ? 'Turn off assistant sharing'
            : review
              ? 'I agree · enable sharing'
              : 'Review optional sharing'
        }
        disabled={save.isPending}
        onPress={() =>
          query.data?.enabled ? save.mutate(false) : review ? save.mutate(true) : setReview(true)
        }
      />
      {save.isError && <Text>Could not change sharing. Try again.</Text>}
    </Tile>
  );
}

function ActionFeedbackForms({ teamId }: { teamId: string }) {
  const query = useQuery({
    queryKey: ['action-feedback', teamId],
    queryFn: () => api.getActionFeedback(teamId),
  });
  return (
    <View>
      {query.data?.map((form) => (
        <Helpfulness key={form.actionId} teamId={teamId} form={form} />
      ))}
    </View>
  );
}

function Helpfulness({ teamId, form }: { teamId: string; form: ActionFeedbackForm }) {
  const client = useQueryClient();
  const [rating, setRating] = useState<number | null | undefined>(
    form.answered ? form.rating : undefined,
  );
  const [consent, setConsent] = useState(false);
  const save = useMutation({
    mutationFn: () =>
      api.saveActionFeedback(teamId, form.actionId, rating ?? null, form.consentVersion),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['action-feedback', teamId] });
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api.withdrawActionFeedback(teamId, form.actionId),
    onSuccess: () => {
      setRating(undefined);
      void client.invalidateQueries({ queryKey: ['action-feedback', teamId] });
    },
  });
  return (
    <Tile>
      <Text variant="headline">{form.title}</Text>
      <Text>
        {form.observation.start} – {form.observation.end}
      </Text>
      <Text>{form.question}</Text>
      <Text>0 = not at all helpful · 5 = very helpful</Text>
      {[0, 1, 2, 3, 4, 5].map((n) => (
        <Choice key={n} label={String(n)} selected={rating === n} onPress={() => setRating(n)} />
      ))}
      <Choice
        label="I didn’t experience this change / unsure"
        selected={rating === null}
        onPress={() => setRating(null)}
      />
      <Text>{form.sharing}</Text>
      <Choice
        label="I agree to this sharing"
        selected={consent}
        onPress={() => setConsent(!consent)}
      />
      <Choice
        label="Save optional feedback"
        disabled={!consent || rating === undefined || save.isPending || withdraw.isPending}
        onPress={() => save.mutate()}
      />
      {form.answered && (
        <Choice
          label="Withdraw feedback"
          disabled={save.isPending || withdraw.isPending}
          onPress={() => withdraw.mutate()}
        />
      )}
      {save.isSuccess && <Text>Feedback saved.</Text>}
      {(save.isError || withdraw.isError) && <Text>Could not save this change.</Text>}
    </Tile>
  );
}

export function ActionFollowupCard({ teamId, actionId }: { teamId: string; actionId: string }) {
  const colors = useColors();
  const [open, setOpen] = useState(false);
  const [showEvidence, setShowEvidence] = useState(false);
  const query = useQuery({
    queryKey: ['action-followup', teamId, actionId],
    queryFn: () => api.getActionFollowup(teamId, actionId),
    enabled: open,
  });
  const result = query.data;
  return (
    <View>
      <Choice label="View five-metric follow-up" onPress={() => setOpen(true)} />
      <Modal visible={open} transparent animationType="fade" onRequestClose={() => setOpen(false)}>
        <View
          style={{
            flex: 1,
            backgroundColor: 'rgba(0,0,0,0.45)',
            justifyContent: 'center',
            alignItems: 'center',
            padding: spacing.lg,
          }}
        >
          <View
            accessibilityViewIsModal
            style={{
              width: '100%',
              maxWidth: 760,
              maxHeight: '90%',
              backgroundColor: colors.surface,
              borderRadius: 22,
              padding: spacing.lg,
              gap: spacing.md,
            }}
          >
            <Text variant="headline">Seven-day follow-up</Text>
            <Choice label="Close follow-up" onPress={() => setOpen(false)} />
            <ScrollView contentContainerStyle={{ gap: spacing.md }} style={{ flexShrink: 1 }}>
              {query.isPending && <Text>Loading figures…</Text>}
              {query.isError && (
                <>
                  <Text>Could not load follow-up.</Text>
                  <Choice
                    label="Retry follow-up"
                    onPress={() => {
                      void query.refetch();
                    }}
                  />
                </>
              )}
              {result?.state === 'not_configured' && (
                <Text>This historical action has no fixed follow-up window.</Text>
              )}
              {result?.observation && (
                <Text>
                  Observation: {result.observation.start} – {result.observation.end}. Baseline:{' '}
                  {result.baseline?.start} – {result.baseline?.end}.
                </Text>
              )}
              {result?.state === 'observing' && (
                <Text>The observation period is still in progress.</Text>
              )}
              {result?.state === 'declined' && (
                <Text>This action was declined; no follow-up is measured.</Text>
              )}
              {result?.state === 'awaiting_confirmation' && (
                <Text>This action is awaiting confirmation.</Text>
              )}
              {result?.figures.map((e) => (
                <View key={e.id}>
                  <Text variant="headline">{metricLabel(e.metrics[0])}</Text>
                  <Text>
                    {e.sufficient
                      ? `${Number(e.stats.median_change) > 0 ? '+' : ''}${e.stats.median_change} ${e.stats.unit === '/min' ? 'breaths/min' : e.stats.unit}`
                      : 'Not enough data'}{' '}
                    · {e.n} contributors
                  </Text>
                </View>
              ))}
              {result?.helpfulness && (
                <View>
                  <Text variant="headline">Optional helpfulness feedback</Text>
                  <Text>
                    {result.helpfulness.sufficient
                      ? `${result.helpfulness.stats.mean} / 5`
                      : 'Not enough ratings'}{' '}
                    · {result.helpfulness.n} ratings
                  </Text>
                </View>
              )}
              {result?.note && <Text>{result.note}</Text>}
              {result?.state === 'ready' && (
                <>
                  <Choice label="View evidence" onPress={() => setShowEvidence(!showEvidence)} />
                  {showEvidence && <Text selectable>{JSON.stringify(result, null, 2)}</Text>}
                </>
              )}
            </ScrollView>
          </View>
        </View>
      </Modal>
    </View>
  );
}
