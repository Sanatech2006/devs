(function (global) {
    'use strict';

    /**
     * Initialize the marks entry workspace: live totals calculation, validation,
     * layout & category filtering, BroadcastChannel cross-tab sync, AJAX draft saving,
     * and final submission confirmation modal.
     */
    function initMarksEntry(options) {
        const cfg = options || {};
        const assignmentId = String(cfg.assignmentId || '');
        const toastTopClass = cfg.toastTopClass || 'top-20';
        const currentTabId = 'devs_tab_' + Math.random().toString(36).substring(2, 9);
        const syncChannelName = 'devs_eval_sync_' + assignmentId;

        const form = document.getElementById('evaluationForm');
        const formAction = document.getElementById('formAction');
        const markInputs = document.querySelectorAll('.mark-input');

        const lotTotalDisplay = document.getElementById('lotTotalDisplay');
        const motTotalDisplay = document.getElementById('motTotalDisplay');
        const hotTotalDisplay = document.getElementById('hotTotalDisplay');

        const bottomLot = document.getElementById('bottomLot');
        const bottomMot = document.getElementById('bottomMot');
        const bottomHot = document.getElementById('bottomHot');
        const bottomGrand = document.getElementById('bottomGrand');
        const gradedCountElem = document.getElementById('gradedCount');

        const saveDraftBtn = document.getElementById('saveDraftBtn');
        const finalSubmitBtn = document.getElementById('finalSubmitBtn');
        const confirmModal = document.getElementById('confirmModal');
        const modalCancelBtn = document.getElementById('modalCancelBtn');
        const modalConfirmBtn = document.getElementById('modalConfirmBtn');

        const modalLot = document.getElementById('modalLot');
        const modalMot = document.getElementById('modalMot');
        const modalHot = document.getElementById('modalHot');
        const modalGrand = document.getElementById('modalGrand');

        // Layout switching (Split, PDF Only, Marks Only) if present
        const pdfPane = document.getElementById('pdfPane');
        const marksPane = document.getElementById('marksPane');
        const btnSplit = document.getElementById('btnSplitView');
        const btnPdfOnly = document.getElementById('btnPdfOnly');
        const btnMarksOnly = document.getElementById('btnMarksOnly');

        if (btnSplit && btnPdfOnly && btnMarksOnly) {
            const setActiveLayoutBtn = function (activeBtn) {
                [btnSplit, btnPdfOnly, btnMarksOnly].forEach(function (b) {
                    b.classList.remove('bg-white', 'shadow-xs', 'text-brand-700', 'font-bold');
                    b.classList.add('text-slate-600');
                });
                activeBtn.classList.add('bg-white', 'shadow-xs', 'text-brand-700', 'font-bold');
                activeBtn.classList.remove('text-slate-600');
            };

            btnSplit.addEventListener('click', function () {
                setActiveLayoutBtn(btnSplit);
                if (pdfPane) {
                    pdfPane.className = 'w-full lg:w-7/12 xl:w-8/12 h-[560px] lg:h-full flex flex-col bg-white rounded-2xl border border-stone-200/90 shadow-soft overflow-hidden transition-all duration-200';
                    pdfPane.classList.remove('hidden');
                }
                if (marksPane) {
                    marksPane.className = 'w-full lg:w-5/12 xl:w-4/12 h-[600px] lg:h-full flex flex-col bg-white rounded-2xl border border-stone-200/90 shadow-soft overflow-hidden transition-all duration-200';
                    marksPane.classList.remove('hidden');
                }
            });

            btnPdfOnly.addEventListener('click', function () {
                setActiveLayoutBtn(btnPdfOnly);
                if (pdfPane) {
                    pdfPane.className = 'w-full h-full flex flex-col bg-white rounded-2xl border border-stone-200/90 shadow-soft overflow-hidden transition-all duration-200';
                    pdfPane.classList.remove('hidden');
                }
                if (marksPane) marksPane.classList.add('hidden');
            });

            btnMarksOnly.addEventListener('click', function () {
                setActiveLayoutBtn(btnMarksOnly);
                if (pdfPane) pdfPane.classList.add('hidden');
                if (marksPane) {
                    marksPane.className = 'w-full h-full flex flex-col bg-white rounded-2xl border border-stone-200/90 shadow-soft overflow-hidden transition-all duration-200';
                    marksPane.classList.remove('hidden');
                }
            });
        }

        // Category Filter Tabs
        const filterBtns = document.querySelectorAll('.category-filter-btn');
        const sectionLot = document.getElementById('sectionLot');
        const sectionMot = document.getElementById('sectionMot');
        const sectionHot = document.getElementById('sectionHot');

        filterBtns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const target = this.dataset.target;
                filterBtns.forEach(function (b) {
                    b.classList.remove('bg-white', 'text-brand-700', 'shadow-xs', 'border', 'border-stone-300');
                    b.classList.add('bg-stone-100/80');
                });
                this.classList.add('bg-white', 'text-brand-700', 'shadow-xs', 'border', 'border-stone-300');
                this.classList.remove('bg-stone-100/80');

                if (sectionLot) sectionLot.classList.toggle('hidden', target !== 'all' && target !== 'lot');
                if (sectionMot) sectionMot.classList.toggle('hidden', target !== 'all' && target !== 'mot');
                if (sectionHot) sectionHot.classList.toggle('hidden', target !== 'all' && target !== 'hot');
            });
        });

        // Cross-tab Sync
        let evalBroadcastChannel = null;
        if (typeof BroadcastChannel !== 'undefined') {
            try {
                evalBroadcastChannel = new BroadcastChannel(syncChannelName);
            } catch (e) {
                evalBroadcastChannel = null;
            }
        }

        function showSyncToast(message, isError) {
            let toast = document.getElementById('syncToastNotification');
            if (!toast) {
                toast = document.createElement('div');
                toast.id = 'syncToastNotification';
                toast.className = `fixed ${toastTopClass} right-6 z-50 bg-slate-900/95 text-white text-xs font-semibold px-4 py-2.5 rounded-2xl shadow-2xl flex items-center gap-2 border border-slate-700/80 backdrop-blur-md transition-all duration-300 transform -translate-y-2 opacity-0 pointer-events-none`;
                document.body.appendChild(toast);
            }
            const dotColor = isError ? 'bg-rose-400' : 'bg-emerald-400';
            toast.innerHTML = `<span class="w-2 h-2 rounded-full ${dotColor} animate-pulse"></span><span></span>`;
            toast.querySelector('span:last-child').textContent = message;
            toast.classList.remove('opacity-0', '-translate-y-2', 'pointer-events-none');
            toast.classList.add('opacity-100', 'translate-y-0');

            clearTimeout(window._syncToastTimeout);
            window._syncToastTimeout = setTimeout(function () {
                toast.classList.add('opacity-0', '-translate-y-2', 'pointer-events-none');
                toast.classList.remove('opacity-100', 'translate-y-0');
            }, 3000);
        }

        function broadcastMarkChange(inputId, value) {
            const payload = {
                type: 'MARK_UPDATE',
                assignmentId: assignmentId,
                inputId: inputId,
                questionId: inputId.replace('input_q_', ''),
                value: value,
                sourceTab: currentTabId,
                timestamp: Date.now()
            };
            if (evalBroadcastChannel) {
                try { evalBroadcastChannel.postMessage(payload); } catch (e) {}
            }
            try {
                localStorage.setItem(`devs_sync_${assignmentId}_${payload.questionId}`, JSON.stringify(payload));
            } catch (e) {}
        }

        function applySyncedMark(payload) {
            if (!payload || payload.assignmentId !== assignmentId || payload.sourceTab === currentTabId) {
                return;
            }
            const input = document.getElementById(payload.inputId);
            if (input && input.value !== payload.value) {
                input.value = payload.value;
                input.classList.add('ring-2', 'ring-emerald-400', 'bg-emerald-50/80');
                setTimeout(function () {
                    input.classList.remove('ring-2', 'ring-emerald-400', 'bg-emerald-50/80');
                }, 900);
                recalculateTotals(false);
                showSyncToast(`✓ Synced question mark = ${payload.value || '0'}`);
            }
        }

        if (evalBroadcastChannel) {
            evalBroadcastChannel.onmessage = function (event) {
                if (!event.data) return;
                if (event.data.type === 'MARK_UPDATE') {
                    applySyncedMark(event.data);
                } else if (event.data.type === 'DRAFT_SAVED' && event.data.sourceTab !== currentTabId) {
                    showSyncToast(`✓ Draft saved from other window at ${event.data.savedAt} (Total: ${event.data.grandTotal})`);
                }
            };
        }

        window.addEventListener('storage', function (e) {
            if (e.key && e.key.startsWith(`devs_sync_${assignmentId}_`)) {
                try { applySyncedMark(JSON.parse(e.newValue)); } catch (err) {}
            } else if (e.key === `devs_draft_saved_${assignmentId}`) {
                try {
                    const data = JSON.parse(e.newValue);
                    if (data && data.sourceTab !== currentTabId) {
                        showSyncToast(`✓ Draft saved from other window at ${data.savedAt} (Total: ${data.grandTotal})`);
                    }
                } catch (err) {}
            }
        });

        function setFieldError(input, message) {
            input.classList.add('input-error');
            const errElem = document.getElementById('error_' + input.id.replace('input_', ''));
            if (errElem) {
                errElem.innerText = message;
                errElem.classList.remove('hidden');
            }
        }

        function clearFieldError(input) {
            input.classList.remove('input-error');
            const errElem = document.getElementById('error_' + input.id.replace('input_', ''));
            if (errElem) errElem.classList.add('hidden');
        }

        function recalculateTotals(shouldBroadcast, changedInput) {
            let lotSum = 0;
            let motSum = 0;
            let hotSum = 0;
            let gradedCount = 0;

            markInputs.forEach(function (input) {
                const raw = input.value.trim();
                const max = parseFloat(input.dataset.max) || 0;
                const cat = input.dataset.category;

                if (raw !== '') {
                    const val = parseFloat(raw);
                    if (isNaN(val) || val < 0) {
                        setFieldError(input, 'Cannot be negative');
                    } else if (val > max) {
                        setFieldError(input, `Max: ${max}`);
                    } else {
                        clearFieldError(input);
                        gradedCount++;
                        if (cat === 'LOT') lotSum += val;
                        else if (cat === 'MOT') motSum += val;
                        else if (cat === 'HOT') hotSum += val;
                    }
                } else {
                    clearFieldError(input);
                }
            });

            const grand = lotSum + motSum + hotSum;
            const format = function (num) { return num.toFixed(2); };

            if (lotTotalDisplay) lotTotalDisplay.innerText = format(lotSum);
            if (motTotalDisplay) motTotalDisplay.innerText = format(motSum);
            if (hotTotalDisplay) hotTotalDisplay.innerText = format(hotSum);
            if (bottomLot) bottomLot.innerText = format(lotSum);
            if (bottomMot) bottomMot.innerText = format(motSum);
            if (bottomHot) bottomHot.innerText = format(hotSum);
            if (bottomGrand) bottomGrand.innerText = format(grand);
            if (gradedCountElem) gradedCountElem.innerText = gradedCount;

            if (shouldBroadcast && changedInput) {
                broadcastMarkChange(changedInput.id, changedInput.value.trim());
            }
            return { lotSum: lotSum, motSum: motSum, hotSum: hotSum, grand: grand };
        }

        markInputs.forEach(function (input) {
            input.addEventListener('input', function () {
                recalculateTotals(true, this);
            });
        });

        recalculateTotals(false);

        // Save Draft via AJAX with structured validation error display
        if (saveDraftBtn && form) {
            saveDraftBtn.addEventListener('click', function () {
                formAction.value = 'save_draft';
                const originalBtnHtml = saveDraftBtn.innerHTML;
                saveDraftBtn.disabled = true;
                saveDraftBtn.innerHTML = '<span class="inline-block animate-spin mr-1">↻</span> Saving...';

                const formData = new FormData(form);
                fetch(form.action, {
                    method: 'POST',
                    body: formData,
                    headers: { 'X-Requested-With': 'XMLHttpRequest' }
                })
                    .then(function (res) {
                        return res.json().then(function (body) {
                            return { ok: res.ok, status: res.status, body: body };
                        });
                    })
                    .then(function (result) {
                        saveDraftBtn.disabled = false;
                        if (!result.ok) {
                            saveDraftBtn.innerHTML = originalBtnHtml;
                            if (result.body && result.body.errors) {
                                Object.keys(result.body.errors).forEach(function (qId) {
                                    const inp = document.getElementById('input_q_' + qId);
                                    if (inp) setFieldError(inp, result.body.errors[qId]);
                                });
                            }
                            showSyncToast((result.body && result.body.message) || 'Validation failed while saving draft.', true);
                            return;
                        }

                        const data = result.body;
                        saveDraftBtn.innerHTML = '✓ Draft Saved';
                        saveDraftBtn.classList.add('bg-emerald-600', 'text-white', 'border-emerald-600');
                        setTimeout(function () {
                            saveDraftBtn.innerHTML = originalBtnHtml;
                            saveDraftBtn.classList.remove('bg-emerald-600', 'text-white', 'border-emerald-600');
                        }, 2200);

                        showSyncToast(`✓ Draft saved at ${data.saved_at} (Total: ${data.grand_total})`);

                        const draftPayload = {
                            type: 'DRAFT_SAVED',
                            assignmentId: assignmentId,
                            savedAt: data.saved_at,
                            grandTotal: data.grand_total,
                            sourceTab: currentTabId
                        };
                        if (evalBroadcastChannel) evalBroadcastChannel.postMessage(draftPayload);
                        try {
                            localStorage.setItem(`devs_draft_saved_${assignmentId}`, JSON.stringify(draftPayload));
                        } catch (e) {}
                    })
                    .catch(function () {
                        saveDraftBtn.disabled = false;
                        saveDraftBtn.innerHTML = originalBtnHtml;
                        form.submit();
                    });
            });
        }

        // Final Submission Validation & Modal
        if (finalSubmitBtn && confirmModal) {
            finalSubmitBtn.addEventListener('click', function () {
                let missingCompulsory = false;
                let invalidMarks = false;

                markInputs.forEach(function (input) {
                    const raw = input.value.trim();
                    const isCompulsory = input.dataset.compulsory === 'true';
                    const max = parseFloat(input.dataset.max) || 0;

                    if (isCompulsory && raw === '') {
                        setFieldError(input, 'Compulsory question');
                        missingCompulsory = true;
                    } else if (raw !== '') {
                        const val = parseFloat(raw);
                        if (isNaN(val) || val < 0 || val > max) {
                            invalidMarks = true;
                        }
                    }
                });

                if (missingCompulsory) {
                    showSyncToast('Please enter marks for all compulsory questions before final submission.', true);
                    return;
                }
                if (invalidMarks) {
                    showSyncToast('Please correct invalid marks before submitting.', true);
                    return;
                }

                const totals = recalculateTotals(false);
                if (modalLot) modalLot.innerText = totals.lotSum.toFixed(2);
                if (modalMot) modalMot.innerText = totals.motSum.toFixed(2);
                if (modalHot) modalHot.innerText = totals.hotSum.toFixed(2);
                if (modalGrand) modalGrand.innerText = totals.grand.toFixed(2);

                confirmModal.classList.remove('hidden');
                confirmModal.classList.add('flex');
            });
        }

        if (modalCancelBtn && confirmModal) {
            modalCancelBtn.addEventListener('click', function () {
                confirmModal.classList.add('hidden');
                confirmModal.classList.remove('flex');
            });
        }

        if (modalConfirmBtn && confirmModal && form) {
            modalConfirmBtn.addEventListener('click', function () {
                formAction.value = 'submit_final';
                confirmModal.classList.add('hidden');
                form.submit();
            });
        }
    }

    global.DEVS = global.DEVS || {};
    global.DEVS.initMarksEntry = initMarksEntry;
})(window);
