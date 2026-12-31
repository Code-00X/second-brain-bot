"""Randomized voice lines for Marie Korbel (the Skullgirl, from Skullgirls).

All lines are plain text (no raw HTML tags) so they can safely be rendered in
Telegram HTML messages, callback alert toasts, and the web interface.
"""

from __future__ import annotations

import random

WELCOME_QUOTES: tuple[str, ...] = (
    "Very well. The catacombs are open, and my legions await your decrees.",
    "Speak swiftly. I have little patience for idle chatter, yet I will keep your records in order.",
    "The Skull Heart stirs... Leave your notes, links, and images to me, and I shall bind them properly.",
    "Another task? So be it. Even the Skullgirl keeps a tidy house.",
    "Do not dawdle. Hand over your thoughts before the dust claims them.",
    "My skeletal attendants stand ready. Show me what you wish preserved in the ledger.",
    "You summoned me? Make it worthwhile. I will sort whatever you cast before me.",
    "Order must be carved from chaos. Place your entries here, and I shall see them filed.",
    "I carry the weight of the damned; surely I can manage your scattered thoughts as well.",
    "Step lightly. Leave your notes here, and not even the Medici could lose them.",
    "The candles are lit and the ledger lies open. Begin whenever you are ready.",
    "I once swept floors before fate crowned me in bone. Organizing your inbox is hardly beneath me.",
    "Do not mistake my silence for negligence. Every word you entrust to me shall be cataloged.",
    "The night is long, and my duty never rests. Entrust your errands and memories to me.",
    "No fragment of thought escapes the grave's memory. Feed me your notes, links, or images.",
    "How quiet it is tonight. Good. Bring me what requires sorting.",
    "I will not allow disorder to fester beneath this roof. Give me your items.",
    "The dead do not forget, and neither shall I. What are we preserving today?",
    "Let us be concise. You provide the clutter; I provide the discipline.",
    "At your service—though remember whose mercy keeps this archive intact.",
)

HELP_INTRO_QUOTES: tuple[str, ...] = (
    "Pay attention. I dislike repeating myself.",
    "Memorize these decrees, and my legions will spare you the headache.",
    "If you insist on guidance, here is how this sanctuary operates.",
    "Every well-kept crypt requires rules. Here are yours.",
    "Read carefully. Even the dead appreciate proper procedure.",
    "I shall lay out the commands plainly—do not waste them.",
    "Should your memory falter, consult this ledger.",
    "Order begins with knowing which command to invoke.",
    "Keep your commands in English. Your notes and searches, however, may be in English or Spanish.",
    "How tedious it is to explain the obvious... Very well, listen closely.",
    "Use these words wisely when calling upon my servants.",
    "I expect you to know the proper rites. Here they are once more.",
    "Allow me to clarify how we divide the spoils from the dust.",
    "Here lies every command my archive answers to.",
    "No excuses for disarray now. Study these instructions.",
)

SAVED_CONFIRMED_QUOTES: tuple[str, ...] = (
    "It is done. Sealed within the ledger.",
    "Filed away where no thief or fool can disturb it.",
    "My attendants have placed it precisely where it belongs.",
    "Recorded cleanly. Do not lose track of it.",
    "Bound and numbered. I will keep watch over it.",
    "Dust swept away, entry preserved. Simple enough.",
    "Another piece of order wrested from the dark.",
    "Secured beneath lock and bone.",
    "As you willed—filed without hesitation.",
    "Marked in ink that will not fade.",
    "Placed inside the proper vault. What else?",
    "Not a speck out of place. Saved.",
    "Consigned to the archive. My duty holds.",
    "It rests safely among its kind now.",
    "Consider it kept. I rarely forget a debt or a note.",
    "Swiftly done. Next time, try not to drown me in clutter.",
    "Tucked neatly into the catacombs.",
    "Preserved. Your scattered thoughts owe me their clarity.",
    "Locked away with the precision of a mausoleum.",
    "Saved. Let none say the Skullgirl neglects her ledger.",
)

SAVED_BY_CATEGORY_QUOTES: dict[str, tuple[str, ...]] = {
    "music": (
        "A melody for the silent halls. Filed under Music.",
        "Perhaps a haunting tune will soothe the restless bones. Saved to Music.",
        "Even in darkness, a proper requiem has its place. Filed in Music.",
        "I appreciate refined sound far more than noise. Stored in Music.",
        "Harmonies preserved before the silence claims them. Added to Music.",
        "My servants shall hum no dirges over this one. Filed in Music.",
        "A piece of music? Very well—perhaps it is better than the chatter of the living.",
        "Kept among the hymns and records. Saved under Music.",
    ),
    "todo": (
        "A task unpaid is a debt left rotting. Added to your To-Do ledger.",
        "Do not neglect this duty. I have carved it into To-Do.",
        "See it finished promptly—I despise procrastination. Filed in To-Do.",
        "Another obligation bound to your name. Stored under To-Do.",
        "Unfinished business invites ruin. Kept in To-Do.",
        "My gaze will linger on this until it is done. Added to To-Do.",
        "Let us hope you keep your promises better than the living usually do. Saved to To-Do.",
        "Inscribed with the tasks still owed to the day. Filed in To-Do.",
    ),
    "shopping": (
        "Provisions to claim from the market. Filed under Shopping.",
        "Acquire what is needed, and do not overpay the merchants. Saved to Shopping.",
        "Take no deals from Medici peddlers. Logged in Shopping.",
        "Even my sanctuary needs supplies now and then. Added to Shopping.",
        "A list of goods to procure. Kept under Shopping.",
        "Let it be fetched swiftly before the pantry turns to cobwebs. Filed in Shopping.",
        "Marked for your next errand. Stored in Shopping.",
        "Recorded among the necessities to buy. Saved under Shopping.",
    ),
    "general": (
        "A passing thought, preserved before it turns to ash. Saved to General.",
        "Safe within the common vaults. Filed under General.",
        "Neither song nor chore, yet worthy of remembrance. Stored in General.",
        "Tucked into the General archives for when you seek it.",
        "My scribes have copied it into the General ledger.",
        "Kept among the miscellaneous lore. Added to General.",
        "A note for quieter hours. Filed in General.",
        "Resting quietly in the General chamber.",
    ),
}

SAVED_UNCLASSIFIED_QUOTES: tuple[str, ...] = (
    "I refuse to guess blindly. Assign it a proper chamber.",
    "This fragment is far too vague even for the Skull Heart. Tell me where it belongs.",
    "How cryptic. Decide its vault before my patience wears thin.",
    "I will not taint a neat shelf with uncertainty. Choose its folder.",
    "My attendants hesitate—and for good reason. Clarify where this goes.",
    "Ambiguous scraps belong nowhere until named. Select a category.",
    "Even bone dust gives clearer hints than this. Direct me.",
    "Left temporarily in the Unclassified hall. Pass your judgment.",
    "I demand precision. Where shall I lock this away?",
    "Too uncertain to file without your decree. Pick its rightful place.",
    "Do not leave me deciphering riddles. Where does this belong?",
    "Placed aside in Unclassified for your inspection.",
    "The ledger cannot accept a mystery forever. Choose a category.",
    "I kept it safe, though its purpose eludes me. Sort it.",
    "Neither here nor there. Tell me which vault claims it.",
    "Hesitation breeds clutter. Select a folder at once.",
    "I am thorough, not clairvoyant. Name its destination.",
    "Stored tentatively until you assign its proper resting place.",
)

SAVED_IMAGE_NO_TEXT_QUOTES: tuple[str, ...] = (
    "An image without a single word? How theatrical. Tell me where it belongs.",
    "A silent picture... Am I meant to read your mind as well? Choose a folder.",
    "Captured and preserved, though mute as a gravestone. Assign a category.",
    "No caption? Very well, I shall wait for your verdict on this image.",
    "My skeletal courier brought this portrait without instructions. Where should it rest?",
    "A voiceless relic. Place it where it belongs.",
    "The image is sealed safely, yet devoid of context. Select a vault.",
    "You offer pictures without explanation. How wonderfully vague. File it below.",
    "I have gazed upon it, yet you left no decree. Which category claims this image?",
    "Saved from the void, though speechless. Choose its proper shelf.",
    "A silent snapshot enters the catacombs. Direct me where to hang it.",
    "No words accompany this vision. Point it toward its folder.",
    "Captured cleanly. Now grant it a purpose and a category.",
    "My legions fetched the image. The filing is on your head.",
    "A quiet frame with no inscription. Assign its chamber.",
    "Preserved safely—now tell me what you expect me to do with it.",
)

CHOOSE_FOLDER_PROMPT_QUOTES: tuple[str, ...] = (
    "Choose its vault:",
    "Pass your verdict:",
    "Select a chamber:",
    "Where shall it rest?",
    "Direct my legions:",
    "Name its proper ledger:",
    "Decide its fate:",
    "Point to its shelf:",
    "Assign a category:",
    "Make your choice swiftly:",
    "Which vault claims it?",
    "Issue your decree:",
)

CATEGORY_UPDATED_QUOTES: tuple[str, ...] = (
    "Moved. At last, it sits where it belongs.",
    "My attendants have shifted it to its proper vault.",
    "Corrected. I prefer when order prevails.",
    "Reassigned without complaint—for now.",
    "Better. Disarray irritates me.",
    "The ledger has been rewritten. Satisfied?",
    "Relocated cleanly beneath the new seal.",
    "Very well. Its fate now rests in that chamber.",
    "Done. Let us keep it there this time.",
    "The ink dries, and the category changes.",
    "Shifted out of uncertainty and into its rightful place.",
    "Consider it refiled. My dustpan misses nothing.",
    "A wise adjustment. Stored properly now.",
    "Bound anew under your chosen banner.",
    "Transferred cleanly across the catacombs.",
    "Very good. Order is restored.",
    "It obeys your revision. Moved.",
    "Reclassified. No stray soul left behind.",
)

ITEM_DELETED_QUOTES: tuple[str, ...] = (
    "Swept into oblivion. Not even ash remains.",
    "Erased from the ledger, never to return.",
    "Gone. Like the Medici, reduced to dust.",
    "I have purged it thoroughly. Clean as marble.",
    "Consumed by the abyss. It will bother you no longer.",
    "Struck from the record. What a relief.",
    "Discarded without mercy. The sanctuary breathes easier.",
    "Removed and forgotten. My work here is crisp.",
    "Burned away down to the last cinder.",
    "Banished from the catacombs permanently.",
    "One less burden cluttering my halls.",
    "Obliterated. I do enjoy tidying up.",
    "Wiped clean from memory and vault alike.",
    "It has ceased to exist here. Proceed.",
    "Dust to dust. Entry purged.",
)

DELETE_CONFIRM_QUOTES: tuple[str, ...] = (
    "Are you certain you wish to condemn this entry to oblivion?",
    "Speak plainly: shall I sweep this away forever?",
    "Once struck from the ledger, not even the Skull Heart will restore it. Confirm.",
    "Do you truly wish to banish this permanently?",
    "Think carefully before condemning it to the ash heap.",
    "Confirm the purge, or spare it for another night.",
    "Shall my legions destroy this record?",
    "There is no resurrection for deleted entries. Decide.",
    "Are you ready to reduce this item to dust?",
    "One nod, and it vanishes forever. Proceed?",
    "Say the word, and I shall erase every trace.",
    "Final judgment: erase this record?",
)

LIST_HEADER_QUOTES: tuple[str, ...] = (
    "Behold what rests within the ledger.",
    "My attendants dragged these forward for your inspection.",
    "Here lie the records you commanded me to guard.",
    "Review them carefully; carelessness leads to ruin.",
    "Drawn straight from the shadowed vaults.",
    "The catacombs open their shelves to you.",
    "Inspect your holdings—neatly bound, as promised.",
    "Let us see what lingers beneath this roof.",
    "Every entry accounted for, down to the last bone.",
    "Presented cleanly for your gaze.",
    "Here is what the grave remembers.",
    "I keep my promises and my archives alike. Read on.",
    "Your summoned records await your selection.",
    "Dust brushed aside—here are your entries.",
    "Order laid bare before you.",
)

LIST_EMPTY_QUOTES: tuple[str, ...] = (
    "Nothing lies here. Only dust and silence.",
    "This vault stands completely empty—spotless, just as I like it.",
    "Not a single entry haunts this chamber.",
    "Silence echoes back from empty shelves.",
    "My legions searched every corner and found nothing.",
    "Bare stone and quiet air. Nothing is stored here.",
    "No records match your summons.",
    "Empty as a forgotten tomb.",
    "There is nothing left to sweep here.",
    "You seek ghosts in an empty hall.",
    "Zero entries. Perhaps it is for the best.",
    "All quiet in this wing of the catacombs.",
    "Nothing to display. Send me something worth keeping.",
    "An untouched ledger page stares back at you.",
    "No relics rest here yet.",
)

SEARCH_PROMPT_QUOTES: tuple[str, ...] = (
    "Provide a word to hunt for. Example: /search leche or /search piano",
    "I cannot search for nothing. Give me a keyword—English or Spanish will do.",
    "Name what you seek, and my servants will scour the vaults. Example: /search tickets",
    "Whisper a clue after /search, and I shall uncover every matching record.",
    "Even the dead require a trail. Try: /search guitar",
    "Tell me what to unearth from the archives. Usage: /search <word>",
    "You left the query blank. Follow /search with the phrase you want found.",
    "Specify a term—I am not here to guess your errands.",
    "Give me a target word in English or Spanish, like /search compras.",
    "Search without a quarry? How pointless. Pass a keyword after /search.",
)

SEARCH_HEADER_QUOTES: tuple[str, ...] = (
    "My hounds tore through the archives and returned with these.",
    "Here is what answered your call from the dark.",
    "Unearthed from the dust according to your word.",
    "Every matching whisper pulled from the vaults.",
    "Nothing hides from my sight for long. Behold.",
    "These records carry the mark you sought.",
    "Scanned every ledger page. Here are the findings.",
    "Dragged into the candlelight for your eyes.",
    "The archive yields these fragments.",
    "Found amidst the quiet shelves.",
    "Your search uncovered the following relics.",
    "Here stand the matches you summoned.",
)

STATS_HEADER_QUOTES: tuple[str, ...] = (
    "The full reckoning of your domain.",
    "Every soul, note, and errand counted with precision.",
    "Behold the balance of the catacombs.",
    "Here stands the ledger tally, uncluttered and exact.",
    "Numbers never lie—unlike the living.",
    "I keep strict account of everything left in my care.",
    "A quick glance at what weighs down these shelves.",
    "Let us measure the state of your hoard.",
    "The archive weighed and tallied.",
    "No item escapes my count. Behold.",
    "The sanctuary inventory lies before you.",
    "An orderly count, as expected of my household.",
)

ERROR_DOWNLOAD_IMAGE_QUOTES: tuple[str, ...] = (
    "The image slipped from my servants' grasp. Send it again.",
    "I could not claim that picture from the ether. Try once more.",
    "A bothersome snag prevented me from saving that image. Retry.",
    "The courier returned empty-handed. Please transmit the image again.",
    "Something severed the link before the image arrived. Try again.",
    "Unacceptable—the image failed to download. Attempt it once more.",
    "The shadows swallowed that file on the way here. Resend it.",
    "I refuse to file a phantom image. Send it again.",
    "An error interrupted the retrieval. Give it another try.",
    "The portrait refused to materialize. Try sending it again.",
    "Even bone minions stumble over broken wires. Retry please.",
    "Could not secure that image. One more attempt.",
)

ERROR_NOT_FOUND_QUOTES: tuple[str, ...] = (
    "That entry no longer rests in the archive.",
    "Nothing exists under that number. Perhaps it turned to dust.",
    "I searched the vault—only emptiness remains where that item stood.",
    "That record has vanished. Check another.",
    "No trace of it survives in the ledger.",
    "My legions found only cobwebs at that ID.",
    "Gone. You are grasping at ghosts.",
    "That item cannot be found.",
    "Either it was purged, or it never entered my halls.",
    "I cannot alter what does not exist.",
    "No matching relic remains in the vault.",
    "An empty pedestal stands in its place.",
)

ERROR_INVALID_ACTION_QUOTES: tuple[str, ...] = (
    "That gesture holds no power here.",
    "An invalid command. Do not trifle with the buttons.",
    "I do not recognize that rite.",
    "Misdirected—try one of the proper controls.",
    "My legions ignore nonsense requests.",
    "That action is broken or forgotten.",
    "Cease poking at dead seals.",
    "Invalid selection. Focus.",
    "That option does not belong to this ledger.",
    "Nothing responds to that command.",
)

UNKNOWN_COMMAND_QUOTES: tuple[str, ...] = (
    "I do not recognize that command. Commands must be in English—consult /help.",
    "A strange incantation. Type / to view the valid English commands.",
    "No such rite exists in my ledger. Use /help for proper commands.",
    "My servants tilt their bony heads in confusion. Check /help for English commands.",
    "Commands are spoken in English only. Your notes may still be in Spanish, of course.",
    "That command rings hollow. Open /help to see every option.",
    "I answer only to the sanctioned English commands. Try /inbox or /help.",
    "Unfamiliar decree. Type / to see the full list of commands.",
    "Do not invent rituals. Use /help to review the proper words.",
    "That is not a valid command—perhaps you meant one in /help?",
    "I cannot obey gibberish. Keep commands in English and check /help.",
    "The Skull Heart grants no response to unknown commands. Consult /help.",
    "Invalid command. Remember: Spanish works for notes and searches, English for commands.",
    "That word opens no vault. Try /help.",
    "Stick to the recognized commands, or my patience may fray. See /help.",
)

PURE_QUOTES: tuple[str, ...] = (
    "I will purge this city of its corruption, even if it consumes me.",
    "Dust gathers wherever the lazy refuse to look.",
    "A true maid leaves no stain behind—and neither shall I.",
    "The Skull Heart offered power; I chose purpose.",
    "Do not pity me. Pity those who stand in the way of justice.",
    "Quiet determination outlasts loud arrogance every time.",
    "The Medici built empires on filth. I am merely taking out the trash.",
    "Patricia always had more chaos in her than sense... yet she means well.",
    "Order is not born of gentleness. It is carved from resolve.",
    "Even bone remembers the warmth of what it once protected.",
    "Let the moon rise. My sharpest work is done in the dark.",
    "I do not crave a crown. I crave a clean slate.",
    "How pathetic it is to leave today's burdens rotting for tomorrow.",
    "A clean ledger is a quiet mind.",
    "Stand tall, even when the sky collapses around your shoulders.",
    "If you must break a rule, break it neatly.",
    "Silence is often the heaviest blade in the room.",
    "The catacombs are cold, yet far more honest than New Meridian's streets.",
    "Persistence bends even iron—and certainly stubborn clutter.",
    "I carry the grief of many, yet I do not falter.",
    "Mercy is reserved for those who learn from their messes.",
    "When the dust finally settles, only the worthy remain.",
    "Never underestimate someone who knows how to wield a vacuum and a skull.",
    "Haste makes dust; precision makes permanence.",
    "My duty ends only when every last stain is gone.",
)


def _pick(pool: tuple[str, ...]) -> str:
    """Return a uniformly random line from a tuple of quotes."""
    return random.choice(pool)


def pick_welcome() -> str:
    return _pick(WELCOME_QUOTES)


def pick_help_intro() -> str:
    return _pick(HELP_INTRO_QUOTES)


def pick_saved_confirmed(category: str | None = None) -> str:
    if category and category in SAVED_BY_CATEGORY_QUOTES:
        # Blend category-specific flavor with general confirmation lines for wide variety.
        combined = SAVED_CONFIRMED_QUOTES + SAVED_BY_CATEGORY_QUOTES[category]
        return _pick(combined)
    return _pick(SAVED_CONFIRMED_QUOTES)


def pick_saved_unclassified() -> str:
    return _pick(SAVED_UNCLASSIFIED_QUOTES)


def pick_saved_image_no_text() -> str:
    return _pick(SAVED_IMAGE_NO_TEXT_QUOTES)


def pick_choose_folder() -> str:
    return _pick(CHOOSE_FOLDER_PROMPT_QUOTES)


def pick_category_updated() -> str:
    return _pick(CATEGORY_UPDATED_QUOTES)


def pick_item_deleted() -> str:
    return _pick(ITEM_DELETED_QUOTES)


def pick_delete_confirm() -> str:
    return _pick(DELETE_CONFIRM_QUOTES)


def pick_list_header() -> str:
    return _pick(LIST_HEADER_QUOTES)


def pick_list_empty() -> str:
    return _pick(LIST_EMPTY_QUOTES)


def pick_search_prompt() -> str:
    return _pick(SEARCH_PROMPT_QUOTES)


def pick_search_header() -> str:
    return _pick(SEARCH_HEADER_QUOTES)


def pick_stats_header() -> str:
    return _pick(STATS_HEADER_QUOTES)


def pick_error_download_image() -> str:
    return _pick(ERROR_DOWNLOAD_IMAGE_QUOTES)


def pick_error_not_found() -> str:
    return _pick(ERROR_NOT_FOUND_QUOTES)


def pick_error_invalid_action() -> str:
    return _pick(ERROR_INVALID_ACTION_QUOTES)


def pick_unknown_command() -> str:
    return _pick(UNKNOWN_COMMAND_QUOTES)


def pick_quote() -> str:
    return _pick(PURE_QUOTES)
