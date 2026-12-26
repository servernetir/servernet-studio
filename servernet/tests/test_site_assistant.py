# SPDX-License-Identifier: AGPL-3.0-only
import pytest
from fastapi import HTTPException
from servernet.hosted.site_assistant import resolve,select_paths,pick_post,related_sources
from servernet.hosted.work import LARAVEL_PATH


def test_select_authorized_files_and_absence_candidate():
    paths=["routes/web.php","resources/views/home.blade.php","resources/views/shared/footer.blade.php",
           "app/Http/Controllers/Calculator.php","resources/css/style.css","resources/views/contact.blade.php"]
    assert "resources/views/shared/footer.blade.php" in select_paths("فوتر سایتم رو عوض کن",paths,"laravel",LARAVEL_PATH)
    chosen=select_paths("یک صفحه خدمات بساز",paths,"laravel",LARAVEL_PATH)
    assert "routes/web.php" in chosen and "resources/views/services.blade.php" in chosen
    assert "services.html" in select_paths("create a services page",["index.html"],"static",LARAVEL_PATH)


@pytest.mark.parametrize("file",[".env","app/X.php","../home.html","uploads/x.html","wp-config.php"])
def test_wrong_site_source_refused(file):
    with pytest.raises(HTTPException):
        select_paths("edit",[file],"static",LARAVEL_PATH)


def test_same_original_and_preserve_unmodified_bytes():
    snapshot=dict(engine="static",files={"a.html":"<p>one two</p>\n","about.html":None})
    job=resolve(dict(action="revise",edits=[dict(file="a.html",find="one",replace="two"),
        dict(file="a.html",find="two",replace="three")],create={"about.html":"About"}),snapshot)
    assert job==dict(action="patch",files={"a.html":"<p>two three</p>\n","about.html":"About"})


@pytest.mark.parametrize("change",[
    dict(action="revise",edits=[dict(file="a.html",find="a",replace="z")]),
    dict(action="revise",edits=[dict(file="a.html",find="ab",replace="z"),dict(file="a.html",find="ba",replace="x")]),
    dict(action="revise",create={"b.html":"new"}),
    dict(action="revise",create={"a.html":"override"}),
    dict(action="revise",edits=[dict(file="a.html",find="aba",replace="<script>alert(1)</script>")]),
    dict(action="write",source="changed")])
def test_unbound_or_ambiguous_edits(change):
    with pytest.raises(ValueError):
        resolve(change,dict(engine="static",files={"a.html":"aba"}))


def test_page_selection_and_permission():
    posts=[dict(id=11,title="خانه",slug="home",front=True),dict(id=22,title="درباره ما",slug="about",front=False)]
    assert pick_post("صفحه اصلی را ویرایش کن",posts)==posts[0]
    assert pick_post("برگه درباره ما را عوض کن",posts)==posts[1]
    assert pick_post("برگه را عوض کن",posts) is None
    snapshot=dict(engine="wordpress",inventory=dict(posts=posts))
    with pytest.raises(ValueError):
        resolve(dict(action="edit",id=22,content="new"),snapshot)
    posts[1]["content"]="old"
    assert resolve(dict(action="edit",id=22,content="new"),snapshot)["id"]==22
    with pytest.raises(ValueError):
        resolve(dict(action="install",slug="example"),snapshot)


def test_workshop_display_is_not_crowded_out_by_asset_boilerplate():
    view="resources/views/sample.blade.php"
    controller="app/Http/Controllers/Workshop.php"
    routes="routes/web.php"
    paths=[routes,controller,view,"app/Http/Controllers/Controller.php","resources/js/app.js",
           "resources/css/app.css","resources/js/bootstrap.js"]
    picked=select_paths("هزینه هر ساعت را در متن و فرمول محاسبه عوض کن",paths,"laravel",LARAVEL_PATH)
    assert set(picked)=={view,controller,routes}
    assert related_sources(paths,{routes:"Route::get('/',[Workshop::class,'show']);"})==[controller]
    assert related_sources(paths,{controller:"return view('sample');"})==[view]
    assert related_sources(paths,{controller:"return view('../../private');"})==[]
