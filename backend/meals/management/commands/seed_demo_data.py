from collections import defaultdict
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from meals.feedback_services import FeedbackRuleError, save_menu_feedback
from meals.menu_services import MenuStateError, VotingRuleError, cast_vote, publish_daily_menu
from meals.models import (
    Canteen,
    CanteenMembership,
    DailyMenu,
    Dish,
    MealFeedback,
    MenuOption,
    User,
    Vote,
)


DEMO_PASSWORD = "MealVoteDemo2026!"
DEMO_USERS = [
    {"email": "platform-admin@mealvote.test", "name": "MealVote Platform Admin", "role": User.Role.PLATFORM_ADMIN},
    {"email": "owner1@mealvote.test", "name": "Asha Sharma", "role": User.Role.CANTEEN_OWNER},
    {"email": "owner2@mealvote.test", "name": "Rohan Mehta", "role": User.Role.CANTEEN_OWNER},
    {"email": "owner3@mealvote.test", "name": "Farah Khan", "role": User.Role.CANTEEN_OWNER},
    {"email": "owner4@mealvote.test", "name": "Dev Patel", "role": User.Role.CANTEEN_OWNER},
    {"email": "owner5@mealvote.test", "name": "Maya Iyer", "role": User.Role.CANTEEN_OWNER},
    {"email": "chef1@mealvote.test", "name": "Kabir Joshi", "role": User.Role.CHEF},
    {"email": "chef2@mealvote.test", "name": "Nisha Rao", "role": User.Role.CHEF},
    {"email": "chef3@mealvote.test", "name": "Imran Ali", "role": User.Role.CHEF},
    {"email": "chef4@mealvote.test", "name": "Tara Nair", "role": User.Role.CHEF},
    {"email": "chef5@mealvote.test", "name": "Arjun Das", "role": User.Role.CHEF},
    *[
        {"email": f"customer{index}@mealvote.test", "name": name, "role": User.Role.CUSTOMER}
        for index, name in enumerate(
            (
                "Anika Sen",
                "Vikram Rao",
                "Leela Kapoor",
                "Omar Sheikh",
                "Priya Nair",
                "Karan Bose",
                "Sana Thomas",
                "Neel Verma",
            ),
            start=1,
        )
    ],
]

CANTEEN_SPECS = [
    {"name": "MealVote Demo · Cedar Hall", "description": "Fresh, homestyle meals for the north campus community.", "address": "12 University Road, North Campus", "contact_number": "+91 98765 10001", "active": True},
    {"name": "MealVote Demo · Banyan Kitchen", "description": "Regional favourites and balanced lunch plates.", "address": "4 Library Lane, Central Campus", "contact_number": "+91 98765 10002", "active": True},
    {"name": "MealVote Demo · Courtyard Café", "description": "Quick meals, snacks, and freshly brewed drinks.", "address": "8 Arts Block, East Campus", "contact_number": "+91 98765 10003", "active": True},
    {"name": "MealVote Demo · Foundry Mess", "description": "Hearty meals prepared daily for the engineering campus.", "address": "2 Workshop Avenue, West Campus", "contact_number": "+91 98765 10004", "active": True},
    {"name": "MealVote Demo · Lakeside Dhaba", "description": "A seasonal canteen currently closed for service.", "address": "19 Lake View Road, South Campus", "contact_number": "+91 98765 10005", "active": False},
]

DISH_SPECS = [
    ("Masala Omelette Pav", "Soft eggs with onion, tomato, and toasted pav.", Dish.Category.BREAKFAST, False),
    ("Poha with Peanuts", "Flattened rice with curry leaves, lemon, and roasted peanuts.", Dish.Category.BREAKFAST, True),
    ("Idli Sambar", "Steamed rice cakes served with lentil sambar.", Dish.Category.BREAKFAST, True),
    ("Aloo Paratha", "Whole-wheat flatbread filled with spiced potato.", Dish.Category.BREAKFAST, True),
    ("Vegetable Upma", "Semolina cooked with seasonal vegetables and spices.", Dish.Category.BREAKFAST, True),
    ("Paneer Tikka Bowl", "Grilled paneer, brown rice, greens, and mint chutney.", Dish.Category.LUNCH, True),
    ("Rajma Chawal", "Slow-cooked kidney beans with steamed basmati rice.", Dish.Category.LUNCH, True),
    ("Chicken Pepper Curry", "Chicken simmered with black pepper and warm spices.", Dish.Category.LUNCH, False),
    ("Chana Masala Thali", "Chickpeas, rice, salad, and seasonal sides.", Dish.Category.LUNCH, True),
    ("Vegetable Hakka Noodles", "Wok-tossed noodles with cabbage, peppers, and carrots.", Dish.Category.LUNCH, True),
    ("Dal Tadka and Jeera Rice", "Yellow lentils tempered with garlic and cumin rice.", Dish.Category.DINNER, True),
    ("Palak Paneer with Roti", "Paneer in spinach gravy with whole-wheat roti.", Dish.Category.DINNER, True),
    ("Kadai Chicken", "Chicken cooked with peppers, tomato, and kadai spices.", Dish.Category.DINNER, False),
    ("Vegetable Biryani", "Fragrant basmati rice layered with vegetables and herbs.", Dish.Category.DINNER, True),
    ("Fish Curry and Rice", "Coastal-style fish curry with steamed rice.", Dish.Category.DINNER, False),
    ("Samosa", "Crisp pastry filled with spiced potatoes and peas.", Dish.Category.SNACK, True),
    ("Masala Corn", "Sweet corn tossed with lime, chilli, and herbs.", Dish.Category.SNACK, True),
    ("Sprout Chaat", "Mixed sprouts with tomato, onion, and tangy chutney.", Dish.Category.SNACK, True),
    ("Banana", "Fresh seasonal banana.", Dish.Category.SNACK, True),
    ("Filter Coffee", "South Indian filter coffee with milk.", Dish.Category.BEVERAGE, True),
    ("Masala Chai", "Black tea simmered with milk and aromatic spices.", Dish.Category.BEVERAGE, True),
    ("Fresh Lime Soda", "Lime, sparkling water, and a touch of mint.", Dish.Category.BEVERAGE, True),
    ("Mango Lassi", "Yoghurt blended with ripe mango.", Dish.Category.BEVERAGE, True),
    ("Buttermilk", "Chilled spiced yoghurt drink with curry leaves.", Dish.Category.BEVERAGE, True),
    ("Gulab Jamun", "Soft milk dumplings in a light cardamom syrup.", Dish.Category.OTHER, True),
]


class Command(BaseCommand):
    help = "Create additive, interconnected MealVote demo data. Existing records are preserved."

    def add_arguments(self, parser):
        # Deliberately no reset flag: the schema has no reliable demo marker that
        # would let a reset distinguish seed rows from subsequent user data.
        return

    def handle(self, *args, **options):
        if not settings.MEALVOTE_ALLOW_DEMO_SEED:
            raise CommandError(
                "Demo seeding is disabled. Set MEALVOTE_ALLOW_DEMO_SEED=true only for a disposable or demo database."
            )
        self.counts = defaultdict(lambda: {"created": 0, "existing": 0})
        self.changed_votes = 0
        self.users = {}
        self.canteens = []
        self.dishes = []
        with transaction.atomic():
            self._seed_users()
            self._seed_canteens_and_memberships()
            self._seed_dishes()
            self._seed_menus()
        self._write_summary()

    def _record(self, model, created):
        self.counts[model]["created" if created else "existing"] += 1

    def _seed_users(self):
        for spec in DEMO_USERS:
            email = spec["email"]
            user = User.objects.filter(email=email).first()
            created = user is None
            if created:
                fields = {"full_name": spec["name"], "role": spec["role"]}
                if spec["role"] == User.Role.PLATFORM_ADMIN:
                    user = User.objects.create_superuser(email=email, password=DEMO_PASSWORD, **fields)
                else:
                    user = User.objects.create_user(email=email, password=DEMO_PASSWORD, **fields)
            elif user.role != spec["role"] or not user.is_active:
                raise CommandError(
                    f"Reserved demo email {email} already exists with an incompatible role or inactive status; no records were changed."
                )
            self.users[email] = user
            self._record("User", created)

    def _seed_canteens_and_memberships(self):
        chefs = [self.users[f"chef{index}@mealvote.test"] for index in range(1, 6)]
        for index, spec in enumerate(CANTEEN_SPECS, start=1):
            owner = self.users[f"owner{index}@mealvote.test"]
            canteen = Canteen.objects.filter(name=spec["name"], owner=owner).order_by("id").first()
            created = canteen is None
            if created:
                canteen = Canteen.objects.create(
                    name=spec["name"],
                    description=spec["description"],
                    address=spec["address"],
                    owner=owner,
                    contact_number=spec["contact_number"],
                    is_active=spec["active"],
                )
            self.canteens.append(canteen)
            self._record("Canteen", created)
            self._ensure_membership(owner, canteen, CanteenMembership.Role.OWNER)
            self._ensure_membership(chefs[index - 1], canteen, CanteenMembership.Role.CHEF)

    def _ensure_membership(self, user, canteen, role):
        membership = CanteenMembership.objects.filter(user=user, canteen=canteen).first()
        created = membership is None
        if created:
            CanteenMembership.objects.create(user=user, canteen=canteen, role=role)
        elif membership.role != role:
            raise CommandError(
                f"Membership for {user.email} at {canteen.name} has role {membership.role}, expected {role}; no records were changed."
            )
        self._record("CanteenMembership", created)

    def _seed_dishes(self):
        for name, description, category, vegetarian in DISH_SPECS:
            dish = Dish.objects.filter(name=name).order_by("id").first()
            created = dish is None
            if created:
                dish = Dish.objects.create(
                    name=name,
                    description=description,
                    category=category,
                    is_vegetarian=vegetarian,
                )
            self.dishes.append(dish)
            self._record("Dish", created)

    def _seed_menus(self):
        today = timezone.localdate()
        for canteen_index, canteen in enumerate(self.canteens):
            draft_date = today + timedelta(days=5)
            draft, draft_created = self._get_or_create_menu(canteen, draft_date)
            self._ensure_options(draft, canteen_index, 4, draft_created)

            if not CANTEEN_SPECS[canteen_index]["active"]:
                continue

            for menu_index, day_offset in enumerate((0, 1, 3, 7)):
                menu_date = today + timedelta(days=day_offset)
                menu, created = self._get_or_create_menu(canteen, menu_date)
                option_rows = self._ensure_options(menu, canteen_index, menu_index, created)
                if created:
                    try:
                        publish_daily_menu(menu)
                    except MenuStateError as exc:
                        raise CommandError(f"Could not publish demo menu {menu}: {exc}") from exc
                if canteen_index == 0 and day_offset == 0:
                    self._seed_changeable_votes(menu, option_rows)
                elif day_offset == 1 and canteen_index in (0, 1, 3):
                    self._seed_tomorrow_votes(canteen_index, menu, option_rows)

        for canteen_index in range(3):
            canteen = self.canteens[canteen_index]
            menu_date = today - timedelta(days=canteen_index + 1)
            menu, created = self._get_or_create_menu(
                canteen,
                menu_date,
                deadline=timezone.now() + timedelta(hours=4),
            )
            option_rows = self._ensure_options(menu, canteen_index, canteen_index + 1, created)
            if created:
                self._seed_historical_votes_and_feedback(menu, option_rows)
            else:
                self._count_historical_existing(menu, option_rows)

    def _get_or_create_menu(self, canteen, menu_date, *, deadline=None):
        menu = DailyMenu.objects.filter(canteen=canteen, menu_date=menu_date).first()
        created = menu is None
        if created:
            menu = DailyMenu.objects.create(
                canteen=canteen,
                menu_date=menu_date,
                voting_deadline=deadline or self._future_deadline(menu_date),
                status=DailyMenu.Status.DRAFT,
            )
        self._record("DailyMenu", created)
        return menu, created

    def _ensure_options(self, menu, canteen_index, menu_index, menu_created):
        existing = list(menu.options.select_related("dish").order_by("display_order", "id"))
        if existing:
            if len(existing) != 4:
                raise CommandError(f"Existing menu {menu.pk} does not contain exactly four options; it was left unchanged.")
            self.counts["MenuOption"]["existing"] += len(existing)
            return existing
        if not menu_created:
            raise CommandError(f"Existing menu {menu.pk} has no options; it was left unchanged.")

        start = (canteen_index * 3 + menu_index * 4) % len(self.dishes)
        options = []
        for display_order in range(1, 5):
            dish = self.dishes[(start + display_order - 1) % len(self.dishes)]
            option = MenuOption.objects.create(
                daily_menu=menu,
                dish=dish,
                display_order=display_order,
            )
            options.append(option)
            self._record("MenuOption", True)
        return options

    def _seed_changeable_votes(self, menu, options):
        customer = self.users["customer1@mealvote.test"]
        if Vote.objects.filter(daily_menu=menu, customer=customer).exists():
            self._record("Vote", False)
        else:
            self._cast_new_vote(menu, customer, options[0])
            _vote, created, changed = cast_vote(menu_id=menu.pk, customer=customer, menu_option=options[1])
            if created:
                self._record("Vote", True)
            if changed:
                self.changed_votes += 1
        self._cast_if_missing(menu, self.users["customer2@mealvote.test"], options[0])
        self._cast_if_missing(menu, self.users["customer3@mealvote.test"], options[1])

    def _seed_tomorrow_votes(self, canteen_index, menu, options):
        if canteen_index == 0:
            assignments = [(0, 0), (1, 0), (2, 0), (3, 0), (4, 1), (5, 1), (6, 2)]
        elif canteen_index == 1:
            assignments = [(0, 0), (1, 0), (2, 0), (3, 1), (4, 1), (5, 1), (6, 2)]
        else:
            assignments = [(0, 0), (1, 1)]
        for customer_index, option_index in assignments:
            customer = self.users[f"customer{customer_index + 1}@mealvote.test"]
            self._cast_if_missing(menu, customer, options[option_index])

    def _seed_historical_votes_and_feedback(self, menu, options):
        menu.status = DailyMenu.Status.OPEN
        menu.save(update_fields=("status",))
        customers = [self.users[f"customer{index}@mealvote.test"] for index in range(1, 5)]
        for customer, option in zip(customers, options):
            self._cast_if_missing(menu, customer, option)
        for index, (customer, option) in enumerate(zip(customers, options)):
            existing = MealFeedback.objects.filter(
                canteen=menu.canteen,
                dish=option.dish,
                customer=customer,
                meal_date=menu.menu_date,
            ).exists()
            if existing:
                self._record("MealFeedback", False)
                continue
            try:
                _feedback, created = save_menu_feedback(
                    menu_id=menu.pk,
                    customer=customer,
                    menu_option=option,
                    rating=(5, 4, 3, 5)[index],
                    comment=(
                        "Fresh and satisfying.",
                        "Good portion and nicely seasoned.",
                        "Enjoyed the flavours.",
                        "Would happily order this again.",
                    )[index],
                )
            except FeedbackRuleError as exc:
                raise CommandError(f"Could not create demo feedback for menu {menu.pk}: {exc}") from exc
            self._record("MealFeedback", created)
        menu.status = DailyMenu.Status.CLOSED
        menu.voting_deadline = timezone.now() - timedelta(minutes=1)
        menu.save(update_fields=("status", "voting_deadline"))

    def _count_historical_existing(self, menu, options):
        customers = [self.users[f"customer{index}@mealvote.test"] for index in range(1, 5)]
        for customer, option in zip(customers, options):
            if Vote.objects.filter(daily_menu=menu, customer=customer).exists():
                self._record("Vote", False)
            if MealFeedback.objects.filter(
                canteen=menu.canteen,
                dish=option.dish,
                customer=customer,
                meal_date=menu.menu_date,
            ).exists():
                self._record("MealFeedback", False)

    def _cast_if_missing(self, menu, customer, option):
        if Vote.objects.filter(daily_menu=menu, customer=customer).exists():
            self._record("Vote", False)
            return
        self._cast_new_vote(menu, customer, option)

    def _cast_new_vote(self, menu, customer, option):
        try:
            _vote, created, _changed = cast_vote(
                menu_id=menu.pk,
                customer=customer,
                menu_option=option,
            )
        except VotingRuleError as exc:
            raise CommandError(f"Could not create demo vote for menu {menu.pk}: {exc}") from exc
        self._record("Vote", created)

    @staticmethod
    def _future_deadline(menu_date):
        candidate = timezone.make_aware(datetime.combine(menu_date, time(hour=23, minute=59)))
        if candidate <= timezone.now() + timedelta(minutes=5):
            candidate = timezone.now() + timedelta(hours=6)
        return candidate

    def _write_summary(self):
        self.stdout.write(self.style.SUCCESS("MealVote demo seed completed (additive; no existing rows were deleted)."))
        for model in ("User", "Canteen", "CanteenMembership", "Dish", "DailyMenu", "MenuOption", "Vote", "MealFeedback"):
            totals = self.counts[model]
            self.stdout.write(f"{model}: created {totals['created']}, already present {totals['existing']}")
        if self.changed_votes:
            self.stdout.write(f"Demo vote changes demonstrated: {self.changed_votes}")
        self.stdout.write("Demo accounts (use the shared password documented in README.md):")
        for spec in DEMO_USERS:
            user = self.users[spec["email"]]
            self.stdout.write(f"  id={user.pk}  {user.email}  role={user.role}")
        self.stdout.write("Demo dishes (use IDs when composing a menu in the current frontend):")
        for dish in self.dishes:
            self.stdout.write(f"  id={dish.pk}  {dish.name}  category={dish.category}")
