
		document.addEventListener('DOMContentLoaded', function() {
		  // Получаем ссылку на форму
		  var form = document.getElementById('filter-form');
		  var searchInput = document.querySelector('.search-field input[name="name_text"]');
		  var searchClear = document.querySelector('.search-clear');
		  var suggestionsBox = document.querySelector('.search-suggestions');
		  var suggestionButtons = suggestionsBox ? suggestionsBox.querySelectorAll('.search-suggestion') : [];
		  var activeSuggestionIndex = -1;
		  var priceMinInput = form ? form.querySelector('input[name="price__gt"]') : null;
		  var priceMaxInput = form ? form.querySelector('input[name="price__lt"]') : null;
		  var priceRange = document.querySelector('.price-range');
		  var priceRangeMin = document.getElementById('price-range-min');
		  var priceRangeMax = document.getElementById('price-range-max');
		  var priceRangeFill = document.querySelector('.price-range-fill');
		  var priceLimitMin = priceRange ? parseInt(priceRange.getAttribute('data-min'), 10) || 0 : 0;
		  var priceLimitMax = priceRange ? parseInt(priceRange.getAttribute('data-max'), 10) || 0 : 0;

		  function updateSearchClear() {
		    if (!searchInput || !searchClear) {
		      return;
		    }
		    searchClear.classList.toggle('is-visible', searchInput.value.trim().length > 0);
		  }

		  function updateSearchSuggestions() {
		    if (!searchInput || !suggestionsBox) {
		      return;
		    }

		    var query = searchInput.value.trim().toLowerCase();
		    var visibleCount = 0;
		    activeSuggestionIndex = -1;
		    suggestionsBox.style.display = '';

		    [].forEach.call(suggestionButtons, function(button) {
		      var name = button.getAttribute('data-building-name') || '';
		      var isMatch = query.length > 0 && name.toLowerCase().indexOf(query) !== -1 && visibleCount < 8;
		      button.style.display = isMatch ? 'block' : 'none';
		      button.classList.remove('is-active');
		      if (isMatch) {
		        visibleCount += 1;
		      }
		    });

		    suggestionsBox.classList.toggle('is-visible', visibleCount > 0);
		  }

		  function getVisibleSuggestions() {
		    return [].filter.call(suggestionButtons, function(button) {
		      return button.style.display !== 'none';
		    });
		  }

		  function setActiveSuggestion(index) {
		    var visibleSuggestions = getVisibleSuggestions();
		    if (!visibleSuggestions.length) {
		      activeSuggestionIndex = -1;
		      return;
		    }

		    activeSuggestionIndex = (index + visibleSuggestions.length) % visibleSuggestions.length;
		    [].forEach.call(visibleSuggestions, function(button, buttonIndex) {
		      button.classList.toggle('is-active', buttonIndex === activeSuggestionIndex);
		    });
		  }

		  function hideSearchSuggestions() {
		    if (suggestionsBox) {
		      suggestionsBox.classList.remove('is-visible');
		      suggestionsBox.style.display = 'none';
		    }
		    activeSuggestionIndex = -1;
		    [].forEach.call(suggestionButtons, function(button) {
		      button.classList.remove('is-active');
		    });
		  }

		  function chooseSuggestion(button) {
		    if (!button || !searchInput || !form) {
		      return;
		    }
		    searchInput.value = button.getAttribute('data-building-name') || '';
		    updateSearchClear();
		    hideSearchSuggestions();
		    if (form.requestSubmit) {
		      form.requestSubmit();
		    } else {
		      form.submit();
		    }
		  }

		  function cleanPrice(value) {
		    return (value || '').replace(/[^\d]/g, '');
		  }

		  function formatPrice(value) {
		    return cleanPrice(value).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
		  }

		  function clampPrice(value) {
		    var numberValue = parseInt(cleanPrice(String(value)), 10);
		    if (isNaN(numberValue)) {
		      return null;
		    }
		    return Math.min(Math.max(numberValue, priceLimitMin), priceLimitMax);
		  }

		  function updatePriceFill() {
		    if (!priceRangeMin || !priceRangeMax || !priceRangeFill || priceLimitMax <= priceLimitMin) {
		      return;
		    }

		    var minValue = parseInt(priceRangeMin.value, 10);
		    var maxValue = parseInt(priceRangeMax.value, 10);
		    var left = ((minValue - priceLimitMin) / (priceLimitMax - priceLimitMin)) * 100;
		    var right = 100 - ((maxValue - priceLimitMin) / (priceLimitMax - priceLimitMin)) * 100;

		    priceRangeFill.style.left = left + '%';
		    priceRangeFill.style.right = right + '%';
		  }

		  function syncPriceFromInputs() {
		    if (!priceRangeMin || !priceRangeMax || !priceMinInput || !priceMaxInput) {
		      return;
		    }

		    var minValue = clampPrice(priceMinInput.value);
		    var maxValue = clampPrice(priceMaxInput.value);

		    if (minValue === null) {
		      minValue = priceLimitMin;
		    }
		    if (maxValue === null) {
		      maxValue = priceLimitMax;
		    }
		    if (minValue > maxValue) {
		      minValue = maxValue;
		    }

		    priceRangeMin.value = minValue;
		    priceRangeMax.value = maxValue;
		    updatePriceFill();
		  }

		  function syncPriceFromRanges(changedRange) {
		    if (!priceRangeMin || !priceRangeMax || !priceMinInput || !priceMaxInput) {
		      return;
		    }

		    var minValue = parseInt(priceRangeMin.value, 10);
		    var maxValue = parseInt(priceRangeMax.value, 10);

		    if (minValue > maxValue && changedRange === priceRangeMin) {
		      maxValue = minValue;
		      priceRangeMax.value = maxValue;
		    } else if (maxValue < minValue && changedRange === priceRangeMax) {
		      minValue = maxValue;
		      priceRangeMin.value = minValue;
		    }

		    priceMinInput.value = minValue === priceLimitMin ? '' : formatPrice(String(minValue));
		    priceMaxInput.value = maxValue === priceLimitMax ? '' : formatPrice(String(maxValue));
		    updatePriceFill();
		  }

		  if (priceRangeMin && priceRangeMax && priceMinInput && priceMaxInput) {
		    syncPriceFromInputs();

		    // Preserve the number of digits to the left of the caret; the presentation separator isn't data.
            function formatKeepingCaret(input) {
              var raw=input.value, start=input.selectionStart==null?raw.length:input.selectionStart, end=input.selectionEnd==null?start:input.selectionEnd;
              var n1=cleanPrice(raw.slice(0,start)).length,n2=cleanPrice(raw.slice(0,end)).length,direction=input.selectionDirection||'none';
              var shown=formatPrice(raw);
              function at(n){if(!n)return 0;for(var i=0,k=0;i<shown.length;i++){if(/[0-9]/.test(shown[i])&&++k===n)return i+1;}return shown.length;}
              if(raw!==shown){input.value=shown;try{input.setSelectionRange(at(n1),at(n2),direction);}catch(_){}}
              syncPriceFromInputs();
            }
            [priceMinInput,priceMaxInput].forEach(function(input){
              input.addEventListener('input',function(e){if(!e.isComposing)formatKeepingCaret(input);});
              input.addEventListener('compositionend',function(){formatKeepingCaret(input);});
              input.addEventListener('beforeinput',function(e){
                var pos=input.selectionStart,v=input.value;if(pos==null||pos!==input.selectionEnd||!e.cancelable)return;
                if(e.inputType==='deleteContentBackward'&&pos>=2&&v[pos-1]===' '){e.preventDefault();input.setRangeText('',pos-2,pos,'start');formatKeepingCaret(input);}
                if(e.inputType==='deleteContentForward'&&v[pos]===' '&&pos+1<v.length){e.preventDefault();input.setRangeText('',pos,pos+2,'start');formatKeepingCaret(input);}
              });
              formatKeepingCaret(input);
            });
            window.addEventListener('pageshow',function(){formatKeepingCaret(priceMinInput);formatKeepingCaret(priceMaxInput);});
            priceRangeMin.addEventListener('input', function() {
		      syncPriceFromRanges(priceRangeMin);
		    });
		    priceRangeMax.addEventListener('input', function() {
		      syncPriceFromRanges(priceRangeMax);
		    });
		  }

		  if (searchInput && searchClear) {
		    updateSearchClear();
		    searchInput.addEventListener('input', function() {
		      updateSearchClear();
		      updateSearchSuggestions();
		    });
		    searchInput.addEventListener('focus', updateSearchSuggestions);
		    searchInput.addEventListener('keydown', function(event) {
		      var visibleSuggestions = getVisibleSuggestions();
		      if (!visibleSuggestions.length && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
		        updateSearchSuggestions();
		        visibleSuggestions = getVisibleSuggestions();
		      }

		      if (event.key === 'ArrowDown' && visibleSuggestions.length) {
		        event.preventDefault();
		        setActiveSuggestion(activeSuggestionIndex + 1);
		      } else if (event.key === 'ArrowUp' && visibleSuggestions.length) {
		        event.preventDefault();
		        setActiveSuggestion(activeSuggestionIndex - 1);
		      } else if (event.key === 'Enter' && activeSuggestionIndex >= 0) {
		        event.preventDefault();
		        chooseSuggestion(visibleSuggestions[activeSuggestionIndex]);
		      } else if (event.key === 'Escape') {
		        hideSearchSuggestions();
		      }
		    });
		    searchClear.addEventListener('click', function() {
		      searchInput.value = '';
		      updateSearchClear();
		      hideSearchSuggestions();
		      searchInput.focus();
		    });
		  }

		  [].forEach.call(suggestionButtons, function(button) {
		    button.addEventListener('pointerdown', function(event) {
		      event.preventDefault();
		      chooseSuggestion(button);
		    });
		  });

		  document.addEventListener('pointerdown', function(event) {
		    if (!event.target.closest('.search-field')) {
		      hideSearchSuggestions();
		    }
		  });

		  // GET carries digits, never display spaces; leave the displayed value intact for Back.
          form.addEventListener('formdata',function(e){
            [priceMinInput,priceMaxInput].forEach(function(input){if(!input)return;var v=cleanPrice(input.value);if(v)e.formData.set(input.name,v);else e.formData.delete(input.name);});
          });
        });
